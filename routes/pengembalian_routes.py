from datetime import datetime
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for, jsonify

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

pengembalian_bp = Blueprint("pengembalian", __name__)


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
    return redirect(url_for("pengembalian.daftar_pengembalian"))


def _tanggal(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _hitung_denda(cursor, tanggal_kembali, tanggal_aktual):
    cursor.execute("""
        SELECT tarif_denda_per_hari
        FROM pengaturan
        ORDER BY id_pengaturan DESC
        LIMIT 1
    """)
    tarif = cursor.fetchone()
    if not tarif:
        raise ValueError("Tarif denda belum diatur pada tabel pengaturan.")

    keterlambatan = max(0, (tanggal_aktual - tanggal_kembali).days)
    jumlah_denda = Decimal(str(tarif["tarif_denda_per_hari"])) * keterlambatan
    return keterlambatan, jumlah_denda


@pengembalian_bp.route("/pengembalian")
def daftar_pengembalian():
    connection = get_mysql_connection()
    pengembalian = []
    penyewaan_aktif = []
    tarif_denda = 0

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT r.*, s.tanggal_sewa, s.tanggal_rencana_kembali,
                       s.total_harga,
                       p.nama AS nama_pelanggan, k.nomor_polisi,
                       k.merk, k.model
                FROM pengembalian r
                JOIN penyewaan s ON s.id_penyewaan = r.id_penyewaan
                JOIN pelanggan p ON p.id_pelanggan = s.id_pelanggan
                JOIN kendaraan k ON k.id_kendaraan = s.id_kendaraan
                ORDER BY r.id_pengembalian DESC
            """)
            pengembalian = cursor.fetchall()

            cursor.execute("""
                SELECT s.id_penyewaan, s.tanggal_sewa,
                       s.tanggal_rencana_kembali,
                       p.nama AS nama_pelanggan, k.nomor_polisi,
                       k.merk, k.model
                FROM penyewaan s
                JOIN pelanggan p ON p.id_pelanggan = s.id_pelanggan
                JOIN kendaraan k ON k.id_kendaraan = s.id_kendaraan
                LEFT JOIN pengembalian r ON r.id_penyewaan = s.id_penyewaan
                WHERE s.status_penyewaan = 'Berjalan'
                  AND r.id_pengembalian IS NULL
                ORDER BY s.tanggal_rencana_kembali
            """)
            penyewaan_aktif = cursor.fetchall()
            cursor.execute("""
                SELECT tarif_denda_per_hari
                FROM pengaturan
                ORDER BY id_pengaturan DESC
                LIMIT 1
            """)
            konfigurasi_denda = cursor.fetchone()
            if konfigurasi_denda:
                tarif_denda = konfigurasi_denda["tarif_denda_per_hari"]
            cursor.close()
        except Exception as e:
            print("ERROR DATA PENGEMBALIAN:", e)
            flash("Gagal mengambil data pengembalian.", "danger")
        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template(
        "pengembalian.html",
        pengembalian=pengembalian,
        penyewaan_aktif=penyewaan_aktif,
        tarif_denda=tarif_denda,
    )


@pengembalian_bp.route("/pengembalian/tambah", methods=["POST"])
def tambah_pengembalian():
    data = request.get_json(silent=True) or request.form

    try:
        id_penyewaan = int(data.get("id_penyewaan", ""))
    except (TypeError, ValueError):
        return buat_respons(False, "Pilih penyewaan yang valid.", "warning", 400)

    tanggal_aktual = _tanggal(data.get("tanggal_pengembalian"))
    kondisi = str(data.get("kondisi_kendaraan", "")).strip()
    if not tanggal_aktual or not kondisi or len(kondisi) > 100:
        return buat_respons(False, "Tanggal dan kondisi kendaraan wajib diisi dengan benar.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id_kendaraan, tanggal_sewa, tanggal_rencana_kembali,
                   status_penyewaan
            FROM penyewaan
            WHERE id_penyewaan = %s
            FOR UPDATE
        """, (id_penyewaan,))
        penyewaan = cursor.fetchone()
        if not penyewaan or penyewaan["status_penyewaan"] != "Berjalan":
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Penyewaan tidak ditemukan atau sudah selesai.", "warning", 400)
        if tanggal_aktual < penyewaan["tanggal_sewa"]:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Tanggal pengembalian tidak boleh sebelum tanggal sewa.", "warning", 400)

        keterlambatan, jumlah_denda = _hitung_denda(
            cursor, penyewaan["tanggal_rencana_kembali"], tanggal_aktual
        )
        cursor.execute("""
            INSERT INTO pengembalian
                (id_penyewaan, tanggal_pengembalian, kondisi_kendaraan,
                 keterlambatan_hari, total_denda)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            id_penyewaan, tanggal_aktual, kondisi, keterlambatan, jumlah_denda
        ))
        id_baru = cursor.lastrowid
        cursor.execute("""
            UPDATE penyewaan
            SET tanggal_pengembalian = %s, status_penyewaan = 'Selesai'
            WHERE id_penyewaan = %s
        """, (tanggal_aktual, id_penyewaan))
        cursor.execute("""
            UPDATE kendaraan SET status_kendaraan = 'Tersedia'
            WHERE id_kendaraan = %s
        """, (penyewaan["id_kendaraan"],))
        if jumlah_denda > 0:
            cursor.execute("""
                INSERT INTO denda (id_pengembalian, jumlah_denda)
                VALUES (%s, %s)
            """, (id_baru, jumlah_denda))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Pengembalian",
            tabel_terkait="pengembalian",
            id_referensi=id_baru,
            detail=(
                f"Mengembalikan penyewaan ID {id_penyewaan}; "
                f"kondisi: {kondisi}; keterlambatan {keterlambatan} hari"
            ),
        )
        if tercatat:
            return buat_respons(True, "Pengembalian berhasil dicatat.", "success", 201)
        else:
            return buat_respons(
                True,
                "Pengembalian tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                201,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH PENGEMBALIAN:", e)
        return buat_respons(False, f"Gagal mencatat pengembalian: {e}", "danger", 500)
    finally:
        connection.close()


@pengembalian_bp.route("/pengembalian/edit/<int:id>", methods=["POST"])
def edit_pengembalian(id):
    data = request.get_json(silent=True) or request.form

    tanggal_aktual = _tanggal(data.get("tanggal_pengembalian"))
    kondisi = str(data.get("kondisi_kendaraan", "")).strip()
    if not tanggal_aktual or not kondisi or len(kondisi) > 100:
        return buat_respons(False, "Tanggal dan kondisi kendaraan wajib diisi dengan benar.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id_penyewaan
            FROM pengembalian
            WHERE id_pengembalian = %s
            FOR UPDATE
        """, (id,))
        pengembalian = cursor.fetchone()
        if not pengembalian:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data pengembalian tidak ditemukan.", "warning", 404)

        id_penyewaan = pengembalian["id_penyewaan"]
        cursor.execute("""
            SELECT tanggal_sewa, tanggal_rencana_kembali
            FROM penyewaan
            WHERE id_penyewaan = %s
            FOR UPDATE
        """, (id_penyewaan,))
        penyewaan = cursor.fetchone()
        if not penyewaan:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data penyewaan terkait tidak ditemukan.", "warning", 404)
        if tanggal_aktual < penyewaan["tanggal_sewa"]:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Tanggal pengembalian tidak boleh sebelum tanggal sewa.", "warning", 400)
        keterlambatan, jumlah_denda = _hitung_denda(
            cursor, penyewaan["tanggal_rencana_kembali"], tanggal_aktual
        )

        cursor.execute("""
            SELECT status_pembayaran
            FROM denda
            WHERE id_pengembalian = %s
            FOR UPDATE
        """, (id,))
        denda = cursor.fetchone()
        if denda and denda["status_pembayaran"] == "Lunas":
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Pengembalian tidak dapat diedit setelah dendanya lunas.", "warning", 400)

        cursor.execute("""
            UPDATE pengembalian
            SET tanggal_pengembalian = %s, kondisi_kendaraan = %s,
                keterlambatan_hari = %s, total_denda = %s
            WHERE id_pengembalian = %s
        """, (tanggal_aktual, kondisi, keterlambatan, jumlah_denda, id))
        cursor.execute("""
            UPDATE penyewaan SET tanggal_pengembalian = %s
            WHERE id_penyewaan = %s
        """, (tanggal_aktual, id_penyewaan))

        if denda:
            cursor.execute("""
                UPDATE denda SET jumlah_denda = %s
                WHERE id_pengembalian = %s
            """, (jumlah_denda, id))
        elif jumlah_denda > 0:
            cursor.execute("""
                INSERT INTO denda (id_pengembalian, jumlah_denda)
                VALUES (%s, %s)
            """, (id, jumlah_denda))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Pengembalian",
            tabel_terkait="pengembalian",
            id_referensi=id,
            detail=f"Mengubah data pengembalian ID {id}",
        )
        if tercatat:
            return buat_respons(True, "Data pengembalian berhasil diperbarui.", "success", 200)
        else:
            return buat_respons(
                True,
                "Data pengembalian diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT PENGEMBALIAN:", e)
        return buat_respons(False, f"Gagal memperbarui pengembalian: {e}", "danger", 500)
    finally:
        connection.close()


@pengembalian_bp.route("/pengembalian/hapus/<int:id>", methods=["POST"])
def hapus_pengembalian(id):
    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id_penyewaan
            FROM pengembalian
            WHERE id_pengembalian = %s
            FOR UPDATE
        """, (id,))
        pengembalian = cursor.fetchone()
        if not pengembalian:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data pengembalian tidak ditemukan.", "warning", 404)

        cursor.execute(
            "SELECT id_denda FROM denda WHERE id_pengembalian = %s",
            (id,),
        )
        if cursor.fetchone():
            connection.rollback()
            cursor.close()
            return buat_respons(
                False,
                "Hapus data denda terkait terlebih dahulu sebelum menghapus pengembalian.",
                "warning",
                400,
            )

        id_penyewaan = pengembalian["id_penyewaan"]
        cursor.execute("""
            SELECT id_kendaraan FROM penyewaan
            WHERE id_penyewaan = %s
            FOR UPDATE
        """, (id_penyewaan,))
        penyewaan = cursor.fetchone()
        cursor.execute(
            "DELETE FROM pengembalian WHERE id_pengembalian = %s", (id,)
        )
        cursor.execute("""
            UPDATE penyewaan
            SET tanggal_pengembalian = NULL, status_penyewaan = 'Berjalan'
            WHERE id_penyewaan = %s
        """, (id_penyewaan,))
        cursor.execute("""
            UPDATE kendaraan SET status_kendaraan = 'Disewa'
            WHERE id_kendaraan = %s
        """, (penyewaan["id_kendaraan"],))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Pengembalian",
            tabel_terkait="pengembalian",
            id_referensi=id,
            detail=f"Menghapus pengembalian ID {id} dan membuka kembali penyewaan",
        )
        if tercatat:
            return buat_respons(True, "Data pengembalian berhasil dihapus.", "success", 200)
        else:
            return buat_respons(
                True,
                "Pengembalian dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS PENGEMBALIAN:", e)
        return buat_respons(False, f"Gagal menghapus pengembalian: {e}", "danger", 500)
    finally:
        connection.close()