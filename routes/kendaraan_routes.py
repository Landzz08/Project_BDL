import re
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

kendaraan_bp = Blueprint("kendaraan", __name__)
PLATE_PATTERN = re.compile(r"^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$", re.IGNORECASE)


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
    return redirect(url_for("kendaraan.daftar_kendaraan"))


@kendaraan_bp.route("/kendaraan")
def daftar_kendaraan():
    connection = get_mysql_connection()
    kendaraan = []

    if connection:
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM kendaraan ORDER BY id_kendaraan DESC")
            kendaraan = cursor.fetchall()
            cursor.close()
        except Exception as e:
            print("ERROR AMBIL KENDARAAN:", e)
            flash("Gagal mengambil data kendaraan.", "danger")
        finally:
            connection.close()
    else:
        flash("Koneksi MySQL gagal.", "danger")

    return render_template("kendaraan.html", kendaraan=kendaraan)


@kendaraan_bp.route("/kendaraan/tambah", methods=["POST"])
def tambah_kendaraan():
    # Mendukung pengambilan data baik dari JSON maupun FormData
    data = request.get_json(silent=True) or request.form

    nomor_polisi = str(data.get("nomor_polisi", "")).strip().upper()
    merk = str(data.get("merk", "")).strip()
    model = str(data.get("model", "")).strip()
    jenis = str(data.get("jenis", "")).strip()
    tahun = str(data.get("tahun", "")).strip()
    harga = str(data.get("harga_sewa_per_hari", "")).strip()

    if not all([nomor_polisi, merk, model, jenis, tahun, harga]):
        return buat_respons(False, "Semua kolom wajib diisi.", "warning", 400)

    if not PLATE_PATTERN.fullmatch(nomor_polisi):
        return buat_respons(False, "Format nomor polisi tidak valid. Contoh: B 1234 CD.", "warning", 400)

    if jenis not in ["Mobil", "Motor"]:
        return buat_respons(False, "Jenis kendaraan tidak valid (pilih Mobil atau Motor).", "danger", 400)

    try:
        tahun_int = int(tahun)
        harga_float = float(harga)
        if tahun_int < 1900 or tahun_int > 2155 or harga_float <= 0:
            raise ValueError("Tahun atau harga tidak valid.")
    except ValueError:
        return buat_respons(False, "Tahun dan harga harus berupa angka yang valid.", "danger", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        query = """
            INSERT INTO kendaraan
            (nomor_polisi, merk, model, jenis, tahun, harga_sewa_per_hari, status_kendaraan)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (nomor_polisi, merk, model, jenis, tahun_int, harga_float, "Tersedia"))
        connection.commit()
        id_baru = cursor.lastrowid
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Kendaraan",
            tabel_terkait="kendaraan",
            id_referensi=id_baru,
            detail=f"Menambahkan kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
        )

        if tercatat:
            return buat_respons(True, "Kendaraan berhasil ditambahkan.", "success", 201)
        else:
            return buat_respons(True, "Kendaraan tersimpan, tetapi log MongoDB gagal dicatat.", "warning", 201)

    except Exception as e:
        connection.rollback()
        if getattr(e, "errno", None) == 1062:
            return buat_respons(False, "Nomor polisi sudah terdaftar.", "danger", 400)
        return buat_respons(False, f"Gagal menambahkan kendaraan: {e}", "danger", 500)
    finally:
        connection.close()


@kendaraan_bp.route("/kendaraan/edit/<int:id>", methods=["POST"])
def edit_kendaraan(id):
    data = request.get_json(silent=True) or request.form

    nomor_polisi = str(data.get("nomor_polisi", "")).strip().upper()
    merk = str(data.get("merk", "")).strip()
    model = str(data.get("model", "")).strip()
    jenis = str(data.get("jenis", "")).strip()
    tahun = str(data.get("tahun", "")).strip()
    harga = str(data.get("harga_sewa_per_hari", "")).strip()
    status = str(data.get("status_kendaraan", "")).strip()

    if not all([nomor_polisi, merk, model, jenis, tahun, harga]):
        return buat_respons(False, "Semua kolom wajib diisi.", "warning", 400)

    if not PLATE_PATTERN.fullmatch(nomor_polisi):
        return buat_respons(False, "Format nomor polisi tidak valid. Contoh: B 1234 CD.", "warning", 400)

    if jenis not in ["Mobil", "Motor"]:
        return buat_respons(False, "Jenis kendaraan tidak valid.", "danger", 400)

    if status not in ["Tersedia", "Disewa", "Perawatan"]:
        return buat_respons(False, "Status kendaraan tidak valid.", "danger", 400)

    try:
        tahun_int = int(tahun)
        harga_float = float(harga)
        if tahun_int < 1900 or tahun_int > 2155 or harga_float <= 0:
            raise ValueError("Tahun atau harga tidak valid.")
    except ValueError:
        return buat_respons(False, "Tahun dan harga tidak valid.", "danger", 400)

    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        query = """
            UPDATE kendaraan
            SET nomor_polisi=%s, merk=%s, model=%s,
                jenis=%s, tahun=%s, harga_sewa_per_hari=%s,
                status_kendaraan=%s
            WHERE id_kendaraan=%s
        """
        cursor.execute(query, (nomor_polisi, merk, model, jenis, tahun_int, harga_float, status, id))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Kendaraan",
            tabel_terkait="kendaraan",
            id_referensi=id,
            detail=f"Mengubah data kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
        )

        if tercatat:
            return buat_respons(True, "Data kendaraan berhasil diperbarui.", "success", 200)
        else:
            return buat_respons(True, "Data diperbarui, tetapi log MongoDB gagal dicatat.", "warning", 200)

    except Exception as e:
        connection.rollback()
        if getattr(e, "errno", None) == 1062:
            return buat_respons(False, "Nomor polisi sudah digunakan kendaraan lain.", "danger", 400)
        return buat_respons(False, f"Gagal memperbarui kendaraan: {e}", "danger", 500)
    finally:
        connection.close()


@kendaraan_bp.route("/kendaraan/hapus/<int:id>", methods=["POST"])
def hapus_kendaraan(id):
    connection = get_mysql_connection()
    if not connection:
        return buat_respons(False, "Koneksi MySQL gagal.", "danger", 500)

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT merk, model, nomor_polisi FROM kendaraan WHERE id_kendaraan = %s", (id,))
        data = cursor.fetchone()

        if data is None:
            return buat_respons(False, "Kendaraan tidak ditemukan.", "warning", 404)

        merk, model, nomor_polisi = data

        cursor.execute("DELETE FROM kendaraan WHERE id_kendaraan = %s", (id,))
        connection.commit()
        cursor.close()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Kendaraan",
            tabel_terkait="kendaraan",
            id_referensi=id,
            detail=f"Menghapus kendaraan {merk} {model} dengan nomor polisi {nomor_polisi}"
        )

        if tercatat:
            return buat_respons(True, "Kendaraan berhasil dihapus.", "success", 200)
        else:
            return buat_respons(True, "Kendaraan dihapus, tetapi log MongoDB gagal dicatat.", "warning", 200)

    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS KENDARAAN:", e)
        return buat_respons(
            False,
            "Kendaraan tidak dapat dihapus. Pastikan tidak memiliki riwayat penyewaan.",
            "danger",
            400
        )
    finally:
        connection.close()