from datetime import datetime
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for, jsonify

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

penyewaan_bp = Blueprint("penyewaan", __name__)


# Fungsi bantu agar mendukung request dari JavaScript (Fetch/JSON) maupun Form HTML biasa
def buat_respons(sukses, pesan, kategori="success", status_code=200):
    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.is_json
        or "application/json" in request.headers.get("Accept", "")
    )
    if is_ajax:
        return jsonify({
            "status": "success" if sukses else "error",
            "success": sukses,
            "message": pesan
        }), status_code

    flash(pesan, kategori)
    return redirect(url_for("penyewaan.daftar_penyewaan"))


def _tanggal(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


@penyewaan_bp.route("/penyewaan")
def daftar_penyewaan():
    connection = get_mysql_connection()
    penyewaan = []
    pelanggan = []
    kendaraan = []

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT s.*, p.nama AS nama_pelanggan,
                       k.nomor_polisi, k.merk, k.model
                FROM penyewaan s
                JOIN pelanggan p ON p.id_pelanggan = s.id_pelanggan
                JOIN kendaraan k ON k.id_kendaraan = s.id_kendaraan
                ORDER BY s.id_penyewaan DESC
            """)
            penyewaan = cursor.fetchall()

            cursor.execute("""
                SELECT id_pelanggan, nama
                FROM pelanggan
                ORDER BY nama
            """)
            pelanggan = cursor.fetchall()

            cursor.execute("""
                SELECT id_kendaraan, nomor_polisi, merk, model,
                       harga_sewa_per_hari, status_kendaraan
                FROM kendaraan
                ORDER BY merk, model
            """)
            kendaraan = cursor.fetchall()
            cursor.close()
        except Exception as e:
            print("ERROR DATA PENYEWAAN:", e)
            flash("Gagal mengambil data penyewaan.", "danger")
        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template(
        "penyewaan.html",
        penyewaan=penyewaan,
        pelanggan=pelanggan,
        kendaraan=kendaraan,
    )


@penyewaan_bp.route("/penyewaan/tambah", methods=["POST"])
def tambah_penyewaan():
    data = request.get_json(silent=True) or request.form

    try:
        id_pelanggan = int(data.get("id_pelanggan", ""))
        id_kendaraan = int(data.get("id_kendaraan", ""))
    except (TypeError, ValueError):
        return buat_respons(False, "Pilih pelanggan dan kendaraan yang valid.", "warning", 400)

    tanggal_sewa = _tanggal(data.get("tanggal_sewa"))
    tanggal_kembali = _tanggal(data.get("tanggal_rencana_kembali"))
    if not tanggal_sewa or not tanggal_kembali or tanggal_kembali <= tanggal_sewa:
        return buat_respons(False, "Tanggal kembali harus sesudah tanggal sewa.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT status_kendaraan, harga_sewa_per_hari
            FROM kendaraan
            WHERE id_kendaraan = %s
            FOR UPDATE
        """, (id_kendaraan,))
        kendaraan = cursor.fetchone()
        if not kendaraan or kendaraan["status_kendaraan"] != "Tersedia":
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Kendaraan tidak tersedia untuk disewa.", "warning", 400)

        jumlah_hari = (tanggal_kembali - tanggal_sewa).days
        total_harga = Decimal(str(kendaraan["harga_sewa_per_hari"])) * jumlah_hari
        cursor.execute("""
            INSERT INTO penyewaan
                (id_pelanggan, id_kendaraan, tanggal_sewa,
                 tanggal_rencana_kembali, total_harga, status_penyewaan)
            VALUES (%s, %s, %s, %s, %s, 'Berjalan')
        """, (
            id_pelanggan, id_kendaraan, tanggal_sewa, tanggal_kembali, total_harga
        ))
        id_baru = cursor.lastrowid
        cursor.execute("""
            UPDATE kendaraan
            SET status_kendaraan = 'Disewa'
            WHERE id_kendaraan = %s
        """, (id_kendaraan,))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id_baru,
            detail=f"Penyewaan kendaraan ID {id_kendaraan} untuk pelanggan ID {id_pelanggan}",
        )
        if tercatat:
            return buat_respons(True, "Penyewaan berhasil ditambahkan.", "success", 201)
        else:
            return buat_respons(
                True,
                "Penyewaan tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                201,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH PENYEWAAN:", e)
        return buat_respons(False, f"Gagal menambahkan penyewaan: {e}", "danger", 500)
    finally:
        connection.close()


@penyewaan_bp.route("/penyewaan/edit/<int:id>", methods=["POST"])
def edit_penyewaan(id):
    data = request.get_json(silent=True) or request.form

    try:
        id_pelanggan = int(data.get("id_pelanggan", ""))
        id_kendaraan = int(data.get("id_kendaraan", ""))
    except (TypeError, ValueError):
        return buat_respons(False, "Pilih pelanggan dan kendaraan yang valid.", "warning", 400)

    tanggal_sewa = _tanggal(data.get("tanggal_sewa"))
    tanggal_kembali = _tanggal(data.get("tanggal_rencana_kembali"))
    if not tanggal_sewa or not tanggal_kembali or tanggal_kembali <= tanggal_sewa:
        return buat_respons(False, "Tanggal kembali harus sesudah tanggal sewa.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id_kendaraan, status_penyewaan
            FROM penyewaan
            WHERE id_penyewaan = %s
            FOR UPDATE
        """, (id,))
        penyewaan = cursor.fetchone()
        if not penyewaan or penyewaan["status_penyewaan"] != "Berjalan":
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Hanya penyewaan yang masih berjalan dapat diedit.", "warning", 400)

        cursor.execute("""
            SELECT status_kendaraan, harga_sewa_per_hari
            FROM kendaraan
            WHERE id_kendaraan = %s
            FOR UPDATE
        """, (id_kendaraan,))
        kendaraan = cursor.fetchone()
        kendaraan_lama = penyewaan["id_kendaraan"]
        if (
            not kendaraan
            or (
                kendaraan["status_kendaraan"] != "Tersedia"
                and id_kendaraan != kendaraan_lama
            )
        ):
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Kendaraan baru tidak tersedia.", "warning", 400)

        jumlah_hari = (tanggal_kembali - tanggal_sewa).days
        total_harga = Decimal(str(kendaraan["harga_sewa_per_hari"])) * jumlah_hari
        cursor.execute("""
            UPDATE penyewaan
            SET id_pelanggan = %s, id_kendaraan = %s, tanggal_sewa = %s,
                tanggal_rencana_kembali = %s, total_harga = %s
            WHERE id_penyewaan = %s
        """, (
            id_pelanggan, id_kendaraan, tanggal_sewa, tanggal_kembali,
            total_harga, id,
        ))
        if id_kendaraan != kendaraan_lama:
            cursor.execute("""
                UPDATE kendaraan SET status_kendaraan = 'Tersedia'
                WHERE id_kendaraan = %s
            """, (kendaraan_lama,))
            cursor.execute("""
                UPDATE kendaraan SET status_kendaraan = 'Disewa'
                WHERE id_kendaraan = %s
            """, (id_kendaraan,))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id,
            detail=f"Mengubah penyewaan ID {id}",
        )
        if tercatat:
            return buat_respons(True, "Penyewaan berhasil diperbarui.", "success", 200)
        else:
            return buat_respons(
                True,
                "Penyewaan diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT PENYEWAAN:", e)
        return buat_respons(False, f"Gagal memperbarui penyewaan: {e}", "danger", 500)
    finally:
        connection.close()


@penyewaan_bp.route("/penyewaan/hapus/<int:id>", methods=["POST"])
def hapus_penyewaan(id):
    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id_kendaraan, status_penyewaan
            FROM penyewaan
            WHERE id_penyewaan = %s
            FOR UPDATE
        """, (id,))
        penyewaan = cursor.fetchone()
        if not penyewaan:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Penyewaan tidak ditemukan.", "warning", 404)
        if penyewaan["status_penyewaan"] != "Berjalan":
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Penyewaan selesai tidak dapat dihapus.", "warning", 400)

        cursor.execute(
            "DELETE FROM penyewaan WHERE id_penyewaan = %s", (id,)
        )
        cursor.execute("""
            UPDATE kendaraan SET status_kendaraan = 'Tersedia'
            WHERE id_kendaraan = %s
        """, (penyewaan["id_kendaraan"],))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id,
            detail=f"Menghapus penyewaan ID {id}",
        )
        if tercatat:
            return buat_respons(True, "Penyewaan berhasil dihapus.", "success", 200)
        else:
            return buat_respons(
                True,
                "Penyewaan dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS PENYEWAAN:", e)
        return buat_respons(False, f"Gagal menghapus penyewaan: {e}", "danger", 500)
    finally:
        connection.close()