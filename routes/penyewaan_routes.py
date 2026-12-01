from datetime import datetime
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

penyewaan_bp = Blueprint("penyewaan", __name__)


def _tanggal(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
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
    try:
        id_pelanggan = int(request.form.get("id_pelanggan", ""))
        id_kendaraan = int(request.form.get("id_kendaraan", ""))
    except ValueError:
        flash("Pilih pelanggan dan kendaraan yang valid.", "warning")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

    tanggal_sewa = _tanggal(request.form.get("tanggal_sewa"))
    tanggal_kembali = _tanggal(request.form.get("tanggal_rencana_kembali"))
    if not tanggal_sewa or not tanggal_kembali or tanggal_kembali <= tanggal_sewa:
        flash("Tanggal kembali harus sesudah tanggal sewa.", "warning")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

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
            flash("Kendaraan tidak tersedia untuk disewa.", "warning")
            return redirect(url_for("penyewaan.daftar_penyewaan"))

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

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id_baru,
            detail=f"Penyewaan kendaraan ID {id_kendaraan} untuk pelanggan ID {id_pelanggan}",
        )
        if tercatat:
            flash("Penyewaan berhasil ditambahkan.", "success")
        else:
            flash(
                "Penyewaan tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH PENYEWAAN:", e)
        flash(f"Gagal menambahkan penyewaan: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("penyewaan.daftar_penyewaan"))


@penyewaan_bp.route("/penyewaan/edit/<int:id>", methods=["POST"])
def edit_penyewaan(id):
    try:
        id_pelanggan = int(request.form.get("id_pelanggan", ""))
        id_kendaraan = int(request.form.get("id_kendaraan", ""))
    except ValueError:
        flash("Pilih pelanggan dan kendaraan yang valid.", "warning")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

    tanggal_sewa = _tanggal(request.form.get("tanggal_sewa"))
    tanggal_kembali = _tanggal(request.form.get("tanggal_rencana_kembali"))
    if not tanggal_sewa or not tanggal_kembali or tanggal_kembali <= tanggal_sewa:
        flash("Tanggal kembali harus sesudah tanggal sewa.", "warning")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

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
            flash("Hanya penyewaan yang masih berjalan dapat diedit.", "warning")
            return redirect(url_for("penyewaan.daftar_penyewaan"))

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
            flash("Kendaraan baru tidak tersedia.", "warning")
            return redirect(url_for("penyewaan.daftar_penyewaan"))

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

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id,
            detail=f"Mengubah penyewaan ID {id}",
        )
        if tercatat:
            flash("Penyewaan berhasil diperbarui.", "success")
        else:
            flash(
                "Penyewaan diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT PENYEWAAN:", e)
        flash(f"Gagal memperbarui penyewaan: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("penyewaan.daftar_penyewaan"))


@penyewaan_bp.route("/penyewaan/hapus/<int:id>", methods=["POST"])
def hapus_penyewaan(id):
    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("penyewaan.daftar_penyewaan"))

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
            flash("Penyewaan tidak ditemukan.", "warning")
            return redirect(url_for("penyewaan.daftar_penyewaan"))
        if penyewaan["status_penyewaan"] != "Berjalan":
            connection.rollback()
            flash("Penyewaan selesai tidak dapat dihapus.", "warning")
            return redirect(url_for("penyewaan.daftar_penyewaan"))

        cursor.execute(
            "DELETE FROM penyewaan WHERE id_penyewaan = %s", (id,)
        )
        cursor.execute("""
            UPDATE kendaraan SET status_kendaraan = 'Tersedia'
            WHERE id_kendaraan = %s
        """, (penyewaan["id_kendaraan"],))
        connection.commit()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Penyewaan",
            tabel_terkait="penyewaan",
            id_referensi=id,
            detail=f"Menghapus penyewaan ID {id}",
        )
        if tercatat:
            flash("Penyewaan berhasil dihapus.", "success")
        else:
            flash(
                "Penyewaan dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS PENYEWAAN:", e)
        flash(f"Gagal menghapus penyewaan: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("penyewaan.daftar_penyewaan"))
