
import re

from flask import Blueprint, render_template, request, redirect, url_for, flash
from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

pelanggan_bp = Blueprint("pelanggan", __name__)

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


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
    nama = request.form.get("nama", "").strip()
    nik = request.form.get("nik", "").strip()
    no_telepon = request.form.get("no_telepon", "").strip()
    alamat = request.form.get("alamat", "").strip()
    email = request.form.get("email", "").strip().lower()

    error_validasi = _validasi_data_pelanggan(
        nama, nik, no_telepon, alamat, email
    )
    if error_validasi:
        flash(error_validasi, "warning")
        return redirect(url_for("pelanggan.daftar_pelanggan"))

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

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Tambah Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id_baru,
                detail=f"Menambahkan pelanggan {nama}"
            )

            if tercatat:
                flash("Pelanggan berhasil ditambahkan.", "success")
            else:
                flash(
                    "Pelanggan tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            print("ERROR TAMBAH PELANGGAN:", e)
            if getattr(e, "errno", None) == 1062:
                flash("NIK atau email sudah terdaftar.", "danger")
            else:
                flash(f"Gagal menambahkan pelanggan: {e}", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("pelanggan.daftar_pelanggan"))


# =====================================
# MENGEDIT PELANGGAN
# =====================================
@pelanggan_bp.route("/pelanggan/edit/<int:id>", methods=["POST"])
def edit_pelanggan(id):
    nama = request.form.get("nama", "").strip()
    nik = request.form.get("nik", "").strip()
    no_telepon = request.form.get("no_telepon", "").strip()
    alamat = request.form.get("alamat", "").strip()
    email = request.form.get("email", "").strip().lower()

    error_validasi = _validasi_data_pelanggan(
        nama, nik, no_telepon, alamat, email
    )
    if error_validasi:
        flash(error_validasi, "warning")
        return redirect(url_for("pelanggan.daftar_pelanggan"))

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

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Edit Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Mengubah data pelanggan {nama}"
            )

            if tercatat:
                flash("Data pelanggan berhasil diperbarui.", "success")
            else:
                flash(
                    "Data pelanggan diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            print("ERROR EDIT PELANGGAN:", e)
            if getattr(e, "errno", None) == 1062:
                flash("NIK atau email sudah digunakan pelanggan lain.", "danger")
            else:
                flash(f"Gagal memperbarui pelanggan: {e}", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("pelanggan.daftar_pelanggan"))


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
                flash("Pelanggan tidak ditemukan.", "warning")
                return redirect(url_for("pelanggan.daftar_pelanggan"))

            nama = data[0]

            cursor.execute(
                "DELETE FROM pelanggan WHERE id_pelanggan=%s",
                (id,)
            )

            connection.commit()

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Hapus Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Menghapus pelanggan {nama}"
            )

            if tercatat:
                flash("Pelanggan berhasil dihapus.", "success")
            else:
                flash(
                    "Pelanggan dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            print("ERROR HAPUS PELANGGAN:", e)

            flash(
                "Pelanggan tidak dapat dihapus karena mungkin "
                "memiliki riwayat penyewaan.",
                "danger"
            )

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("pelanggan.daftar_pelanggan"))
