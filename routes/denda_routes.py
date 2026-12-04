from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for, jsonify

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

denda_bp = Blueprint("denda", __name__)
STATUS_DENDA = ("Belum Dibayar", "Lunas")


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
    return redirect(url_for("denda.daftar_denda"))


def _jumlah_denda(value):
    try:
        jumlah = Decimal(str(value).strip())
    except (InvalidOperation, TypeError):
        return None
    if not jumlah.is_finite() or jumlah < 0 or jumlah > Decimal("9999999999.99"):
        return None
    return jumlah


@denda_bp.route("/denda")
def daftar_denda():
    connection = get_mysql_connection()
    denda = []
    pengembalian = []

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT d.*, r.id_penyewaan, r.tanggal_pengembalian,
                       r.keterlambatan_hari, p.nama AS nama_pelanggan,
                       k.nomor_polisi, k.merk, k.model
                FROM denda d
                JOIN pengembalian r ON r.id_pengembalian = d.id_pengembalian
                JOIN penyewaan s ON s.id_penyewaan = r.id_penyewaan
                JOIN pelanggan p ON p.id_pelanggan = s.id_pelanggan
                JOIN kendaraan k ON k.id_kendaraan = s.id_kendaraan
                ORDER BY d.id_denda DESC
            """)
            denda = cursor.fetchall()

            cursor.execute("""
                SELECT r.id_pengembalian, r.total_denda,
                       r.tanggal_pengembalian, p.nama AS nama_pelanggan,
                       k.nomor_polisi, k.merk, k.model
                FROM pengembalian r
                JOIN penyewaan s ON s.id_penyewaan = r.id_penyewaan
                JOIN pelanggan p ON p.id_pelanggan = s.id_pelanggan
                JOIN kendaraan k ON k.id_kendaraan = s.id_kendaraan
                LEFT JOIN denda d ON d.id_pengembalian = r.id_pengembalian
                WHERE d.id_denda IS NULL
                ORDER BY r.id_pengembalian DESC
            """)
            pengembalian = cursor.fetchall()
            cursor.close()
        except Exception as e:
            print("ERROR DATA DENDA:", e)
            flash("Gagal mengambil data denda.", "danger")
        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template(
        "denda.html",
        denda=denda,
        pengembalian=pengembalian,
        status_denda=STATUS_DENDA,
    )


@denda_bp.route("/denda/tambah", methods=["POST"])
def tambah_denda():
    data = request.get_json(silent=True) or request.form

    try:
        id_pengembalian = int(data.get("id_pengembalian", ""))
    except (TypeError, ValueError):
        return buat_respons(False, "Pilih data pengembalian yang valid.", "warning", 400)

    jumlah = _jumlah_denda(data.get("jumlah_denda", ""))
    status = str(data.get("status_pembayaran", "Belum Dibayar")).strip()
    if jumlah is None or status not in STATUS_DENDA:
        return buat_respons(False, "Jumlah atau status pembayaran denda tidak valid.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO denda
                (id_pengembalian, jumlah_denda, status_pembayaran)
            VALUES (%s, %s, %s)
        """, (id_pengembalian, jumlah, status))
        id_baru = cursor.lastrowid
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Denda",
            tabel_terkait="denda",
            id_referensi=id_baru,
            detail=f"Menambahkan denda untuk pengembalian ID {id_pengembalian}",
        )
        if tercatat:
            return buat_respons(True, "Denda berhasil ditambahkan.", "success", 201)
        else:
            return buat_respons(
                True,
                "Denda tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                201,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH DENDA:", e)
        return buat_respons(False, f"Gagal menambahkan denda: {e}", "danger", 500)
    finally:
        connection.close()


@denda_bp.route("/denda/edit/<int:id>", methods=["POST"])
def edit_denda(id):
    data = request.get_json(silent=True) or request.form

    jumlah = _jumlah_denda(data.get("jumlah_denda", ""))
    status = str(data.get("status_pembayaran", "")).strip()
    if jumlah is None or status not in STATUS_DENDA:
        return buat_respons(False, "Jumlah atau status pembayaran denda tidak valid.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT id_denda FROM denda WHERE id_denda = %s", (id,)
        )
        if cursor.fetchone() is None:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data denda tidak ditemukan.", "warning", 404)

        cursor.execute("""
            UPDATE denda
            SET jumlah_denda = %s, status_pembayaran = %s
            WHERE id_denda = %s
        """, (jumlah, status, id))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Mengubah denda ID {id}; status {status}",
        )
        if tercatat:
            return buat_respons(True, "Data denda berhasil diperbarui.", "success", 200)
        else:
            return buat_respons(
                True,
                "Denda diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT DENDA:", e)
        return buat_respons(False, f"Gagal memperbarui denda: {e}", "danger", 500)
    finally:
        connection.close()


@denda_bp.route("/denda/status/<int:id>", methods=["POST"])
def ubah_status_denda(id):
    data = request.get_json(silent=True) or request.form

    status = str(data.get("status_pembayaran", "")).strip()
    if status not in STATUS_DENDA:
        return buat_respons(False, "Status pembayaran denda tidak valid.", "warning", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT id_denda FROM denda WHERE id_denda = %s", (id,))
        if cursor.fetchone() is None:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data denda tidak ditemukan.", "warning", 404)

        cursor.execute("""
            UPDATE denda SET status_pembayaran = %s
            WHERE id_denda = %s
        """, (status, id))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Ubah Status Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Status pembayaran denda ID {id} menjadi {status}",
        )
        if tercatat:
            return buat_respons(True, "Status pembayaran denda berhasil diperbarui.", "success", 200)
        else:
            return buat_respons(
                True,
                "Status diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR STATUS DENDA:", e)
        return buat_respons(False, f"Gagal memperbarui status denda: {e}", "danger", 500)
    finally:
        connection.close()


@denda_bp.route("/denda/hapus/<int:id>", methods=["POST"])
def hapus_denda(id):
    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM denda WHERE id_denda = %s", (id,))
        if cursor.rowcount == 0:
            connection.rollback()
            cursor.close()
            return buat_respons(False, "Data denda tidak ditemukan.", "warning", 404)
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Menghapus denda ID {id}",
        )
        if tercatat:
            return buat_respons(True, "Data denda berhasil dihapus.", "success", 200)
        else:
            return buat_respons(
                True,
                "Denda dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
                200,
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS DENDA:", e)
        return buat_respons(False, f"Gagal menghapus denda: {e}", "danger", 500)
    finally:
        connection.close()