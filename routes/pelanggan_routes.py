
from flask import Blueprint, render_template, request, redirect, url_for, flash
from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

pelanggan_bp = Blueprint("pelanggan", __name__)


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
    email = request.form.get("email", "").strip()

    if not all([nama, nik, no_telepon, alamat, email]):
        flash("Semua kolom wajib diisi.", "warning")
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

            catat_aktivitas(
                user="Admin",
                aktivitas="Tambah Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id_baru,
                detail=f"Menambahkan pelanggan {nama}"
            )

            flash("Pelanggan berhasil ditambahkan.", "success")

        except Exception as e:
            connection.rollback()
            print("ERROR TAMBAH PELANGGAN:", e)
            flash(f"Gagal menambahkan pelanggan: {e}", "danger")

        finally:
            connection.close()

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
    email = request.form.get("email", "").strip()

    if not all([nama, nik, no_telepon, alamat, email]):
        flash("Semua kolom wajib diisi.", "warning")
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

            catat_aktivitas(
                user="Admin",
                aktivitas="Edit Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Mengubah data pelanggan {nama}"
            )

            flash("Data pelanggan berhasil diperbarui.", "success")

        except Exception as e:
            connection.rollback()
            print("ERROR EDIT PELANGGAN:", e)
            flash(f"Gagal memperbarui pelanggan: {e}", "danger")

        finally:
            connection.close()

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

            catat_aktivitas(
                user="Admin",
                aktivitas="Hapus Pelanggan",
                tabel_terkait="pelanggan",
                id_referensi=id,
                detail=f"Menghapus pelanggan {nama}"
            )

            flash("Pelanggan berhasil dihapus.", "success")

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

    return redirect(url_for("pelanggan.daftar_pelanggan"))
