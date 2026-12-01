
import re

from flask import Blueprint, render_template, request, redirect, url_for, flash
from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

kendaraan_bp = Blueprint("kendaraan", __name__)
PLATE_PATTERN = re.compile(r"^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$", re.IGNORECASE)



@kendaraan_bp.route("/kendaraan")
def daftar_kendaraan():
    connection = get_mysql_connection()
    kendaraan = []

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)

            cursor.execute("SELECT * FROM kendaraan")
            kendaraan = cursor.fetchall()

            print("JUMLAH KENDARAAN:", len(kendaraan))
            print("DATA KENDARAAN:", kendaraan)

            cursor.close()

        except Exception as e:
            print("ERROR AMBIL KENDARAAN:", e)
            flash("Gagal mengambil data kendaraan.", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template(
        "kendaraan.html",
        kendaraan=kendaraan
    )



@kendaraan_bp.route("/kendaraan/tambah", methods=["POST"])
def tambah_kendaraan():
    nomor_polisi = request.form.get("nomor_polisi", "").strip().upper()
    merk = request.form.get("merk", "").strip()
    model = request.form.get("model", "").strip()
    jenis = request.form.get("jenis", "").strip()
    tahun = request.form.get("tahun", "").strip()
    harga = request.form.get("harga_sewa_per_hari", "").strip()

    if not all([nomor_polisi, merk, model, jenis, tahun, harga]):
        flash("Semua kolom wajib diisi.", "warning")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    if not PLATE_PATTERN.fullmatch(nomor_polisi):
        flash("Format nomor polisi tidak valid. Contoh: B 1234 CD.", "warning")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    if jenis not in ["Mobil", "Motor"]:
        flash("Jenis kendaraan tidak valid.", "danger")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    try:
        tahun = int(tahun)
        harga = float(harga)

        if tahun < 1900 or tahun > 2155 or harga <= 0:
            raise ValueError("Tahun atau harga tidak valid.")

    except ValueError:
        flash("Tahun dan harga harus berupa angka yang valid.", "danger")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()
            query = """
                INSERT INTO kendaraan
                (nomor_polisi, merk, model, jenis, tahun,
                 harga_sewa_per_hari, status_kendaraan)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(
                query,
                (nomor_polisi, merk, model, jenis, tahun,
                 harga, "Tersedia")
            )
            connection.commit()
            id_baru = cursor.lastrowid
            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Tambah Kendaraan",
                tabel_terkait="kendaraan",
                id_referensi=id_baru,
                detail=f"Menambahkan kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
            )
            if tercatat:
                flash("Kendaraan berhasil ditambahkan.", "success")
            else:
                flash(
                    "Kendaraan tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            if getattr(e, "errno", None) == 1062:
                flash("Nomor polisi sudah terdaftar.", "danger")
            else:
                flash(f"Gagal menambahkan kendaraan: {e}", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("kendaraan.daftar_kendaraan"))


@kendaraan_bp.route("/kendaraan/edit/<int:id>", methods=["POST"])
def edit_kendaraan(id):
    nomor_polisi = request.form.get("nomor_polisi", "").strip().upper()
    merk = request.form.get("merk", "").strip()
    model = request.form.get("model", "").strip()
    jenis = request.form.get("jenis", "").strip()
    tahun = request.form.get("tahun", "").strip()
    harga = request.form.get("harga_sewa_per_hari", "").strip()
    status = request.form.get("status_kendaraan", "").strip()

    if not all([nomor_polisi, merk, model, jenis, tahun, harga]):
        flash("Semua kolom wajib diisi.", "warning")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    if not PLATE_PATTERN.fullmatch(nomor_polisi):
        flash("Format nomor polisi tidak valid. Contoh: B 1234 CD.", "warning")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    if jenis not in ["Mobil", "Motor"]:
        flash("Jenis kendaraan tidak valid.", "danger")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    if status not in ["Tersedia", "Disewa", "Perawatan"]:
        flash("Status kendaraan tidak valid.", "danger")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    try:
        tahun = int(tahun)
        harga = float(harga)

        if tahun < 1900 or tahun > 2155 or harga <= 0:
            raise ValueError("Tahun atau harga tidak valid.")

    except ValueError:
        flash("Tahun dan harga tidak valid.", "danger")
        return redirect(url_for("kendaraan.daftar_kendaraan"))

    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()
            query = """
                UPDATE kendaraan
                SET nomor_polisi=%s, merk=%s, model=%s,
                    jenis=%s, tahun=%s, harga_sewa_per_hari=%s,
                    status_kendaraan=%s
                WHERE id_kendaraan=%s
            """
            cursor.execute(
                query,
                (nomor_polisi, merk, model, jenis, tahun,
                 harga, status, id)
            )
            connection.commit()


            print("MySQL berhasil update kendaraan.")

            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Edit Kendaraan",
                tabel_terkait="kendaraan",
                id_referensi=id,
                detail=f"Mengubah data kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
            )

            if tercatat:
                flash("Data kendaraan berhasil diperbarui.", "success")
            else:
                flash(
                    "Data kendaraan diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            if getattr(e, "errno", None) == 1062:
                flash("Nomor polisi sudah digunakan kendaraan lain.", "danger")
            else:
                flash(f"Gagal memperbarui kendaraan: {e}", "danger")

        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("kendaraan.daftar_kendaraan"))



@kendaraan_bp.route("/kendaraan/hapus/<int:id>", methods=["POST"])
def hapus_kendaraan(id):
    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()

            # Ambil informasi kendaraan sebelum dihapus
            cursor.execute(
                "SELECT merk, model, nomor_polisi FROM kendaraan WHERE id_kendaraan = %s",
                (id,)
            )

            data = cursor.fetchone()

            if data is None:
                flash("Kendaraan tidak ditemukan.", "warning")
                return redirect(url_for("kendaraan.daftar_kendaraan"))

            merk, model, nomor_polisi = data

            # Hapus kendaraan dari MySQL
            cursor.execute(
                "DELETE FROM kendaraan WHERE id_kendaraan = %s",
                (id,)
            )

            connection.commit()

            # Catat aktivitas ke MongoDB
            tercatat = catat_aktivitas(
                user="Admin",
                aktivitas="Hapus Kendaraan",
                tabel_terkait="kendaraan",
                id_referensi=id,
                detail=f"Menghapus kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
            )

            if tercatat:
                flash("Kendaraan berhasil dihapus.", "success")
            else:
                flash(
                    "Kendaraan dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                    "warning"
                )

        except Exception as e:
            connection.rollback()
            print("ERROR HAPUS KENDARAAN:", e)

            flash(
                "Kendaraan tidak dapat dihapus. "
                "Pastikan kendaraan tidak memiliki riwayat penyewaan.",
                "danger"
            )

        finally:
            connection.close()

    else:
        flash("Koneksi MySQL gagal.", "danger")

    return redirect(url_for("kendaraan.daftar_kendaraan"))
