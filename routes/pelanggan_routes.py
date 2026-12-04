import re

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

pelanggan_bp = Blueprint("pelanggan", __name__)

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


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
    return redirect(url_for("pelanggan.daftar_pelanggan"))


def _validasi_data_pelanggan(nama, nik, no_telepon, alamat, email):
    if not all([nama, nik, no_telepon, alamat, email]):
        return "Semua kolom wajib diisi."
    if not re.fullmatch(r"[0-9]{16}", nik):
        return "NIK harus terdiri dari 16 angka."
    if len(email) > 100 or not EMAIL_PATTERN.fullmatch(email):
        return "Format email tidak valid."
    return None


# =====================================
# MENAMPILKAN DATA PELANGGAN
# =====================================
@pelanggan_bp.route("/pelanggan")
def daftar_pelanggan():
    connection = get_mysql_connection()
    pelanggan = []

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT * FROM pelanggan ORDER BY id_pelanggan DESC"
            )
            pelanggan = cursor.fetchall()
            cursor.close()

        except Exception as e:
            print("ERROR DATA PELANGGAN:", e)
            flash("Gagal mengambil data pelanggan.", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template(
        "pelanggan.html",
        pelanggan=pelanggan
    )


# =====================================
# MENAMBAH PELANGGAN
# =====================================
@pelanggan_bp.route("/pelanggan/tambah", methods=["POST"])
def tambah_pelanggan():
    data = request.get_json(silent=True) or request.form

    nama = str(data.get("nama", "")).strip()
    nik = str(data.get("nik", "")).strip()
    no_telepon = str(data.get("no_telepon", "")).strip()
    alamat = str(data.get("alamat", "")).strip()
    email = str(data.get("email", "")).strip().lower()

    error_validasi = _validasi_data_pelanggan(
        nama, nik, no_telepon, alamat, email
    )
    if error_validasi:
        return buat_respons(False, error_validasi, "warning", 400)

    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()

            query = """
                INSERT INTO pelanggan
                (nama, nik, no_telepon, alamat, email)
                VALUES (%s, %s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (nama, nik, no_telepon, alamat, email)
            )

            id_baru = cursor.lastrowid
            connection.commit()
            cursor.close()

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Tambah Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id_baru,
                detail=f"Menambahkan pelanggan {nama}"
            )

            if tercatat:
                return buat_respons(True, "Pelanggan berhasil ditambahkan.", "success", 201)
            else:
                return buat_respons(
                    True,
                    "Pelanggan tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning",
                    201
                )

        except Exception as e:
            connection.rollback()
            print("ERROR TAMBAH PELANGGAN:", e)
            if getattr(e, "errno", None) == 1062:
                return buat_respons(False, "NIK atau email sudah terdaftar.", "danger", 400)
            else:
                return buat_respons(False, f"Gagal menambahkan pelanggan: {e}", "danger", 500)

        finally:
            connection.close()
    else:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)


# =====================================
# MENGEDIT PELANGGAN
# =====================================
@pelanggan_bp.route("/pelanggan/edit/<int:id>", methods=["POST"])
def edit_pelanggan(id):
    data = request.get_json(silent=True) or request.form

    nama = str(data.get("nama", "")).strip()
    nik = str(data.get("nik", "")).strip()
    no_telepon = str(data.get("no_telepon", "")).strip()
    alamat = str(data.get("alamat", "")).strip()
    email = str(data.get("email", "")).strip().lower()

    error_validasi = _validasi_data_pelanggan(
        nama, nik, no_telepon, alamat, email
    )
    if error_validasi:
        return buat_respons(False, error_validasi, "warning", 400)

    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()

            query = """
                UPDATE pelanggan
                SET nama=%s, nik=%s, no_telepon=%s,
                    alamat=%s, email=%s
                WHERE id_pelanggan=%s
            """

            cursor.execute(
                query,
                (nama, nik, no_telepon, alamat, email, id)
            )

            connection.commit()
            cursor.close()

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Edit Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Mengubah data pelanggan {nama}"
            )

            if tercatat:
                return buat_respons(True, "Data pelanggan berhasil diperbarui.", "success", 200)
            else:
                return buat_respons(
                    True,
                    "Data pelanggan diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning",
                    200
                )

        except Exception as e:
            connection.rollback()
            print("ERROR EDIT PELANGGAN:", e)
            if getattr(e, "errno", None) == 1062:
                return buat_respons(False, "NIK atau email sudah digunakan pelanggan lain.", "danger", 400)
            else:
                return buat_respons(False, f"Gagal memperbarui pelanggan: {e}", "danger", 500)

        finally:
            connection.close()
    else:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)


# =====================================
# MENGHAPUS PELANGGAN
# =====================================
@pelanggan_bp.route("/pelanggan/hapus/<int:id>", methods=["POST"])
def hapus_pelanggan(id):
    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()

            cursor.execute(
                "SELECT nama FROM pelanggan WHERE id_pelanggan=%s",
                (id,)
            )

            data = cursor.fetchone()

            if data is None:
                return buat_respons(False, "Pelanggan tidak ditemukan.", "warning", 404)

            nama = data[0]

            cursor.execute(
                "DELETE FROM pelanggan WHERE id_pelanggan=%s",
                (id,)
            )

            connection.commit()
            cursor.close()

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Hapus Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Menghapus pelanggan {nama}"
            )

            if tercatat:
                return buat_respons(True, "Pelanggan berhasil dihapus.", "success", 200)
            else:
                return buat_respons(
                    True,
                    "Pelanggan dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning",
                    200
                )

        except Exception as e:
            connection.rollback()
            print("ERROR HAPUS PELANGGAN:", e)

            return buat_respons(
                False,
                "Pelanggan tidak dapat dihapus karena mungkin memiliki riwayat penyewaan.",
                "danger",
                400
            )

        finally:
            connection.close()
    else:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)