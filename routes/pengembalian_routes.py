from datetime import datetime
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

pengembalian_bp = Blueprint("pengembalian", __name__)


def _tanggal(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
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
    try:
        id_penyewaan = int(request.form.get("id_penyewaan", ""))
    except ValueError:
        flash("Pilih penyewaan yang valid.", "warning")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

    tanggal_aktual = _tanggal(request.form.get("tanggal_pengembalian"))
    kondisi = request.form.get("kondisi_kendaraan", "").strip()
    if not tanggal_aktual or not kondisi or len(kondisi) > 100:
        flash("Tanggal dan kondisi kendaraan wajib diisi dengan benar.", "warning")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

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
            flash("Penyewaan tidak ditemukan atau sudah selesai.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))
        if tanggal_aktual < penyewaan["tanggal_sewa"]:
            connection.rollback()
            flash("Tanggal pengembalian tidak boleh sebelum tanggal sewa.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))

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
            flash("Pengembalian berhasil dicatat.", "success")
        else:
            flash(
                "Pengembalian tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH PENGEMBALIAN:", e)
        flash(f"Gagal mencatat pengembalian: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("pengembalian.daftar_pengembalian"))


@pengembalian_bp.route("/pengembalian/edit/<int:id>", methods=["POST"])
def edit_pengembalian(id):
    tanggal_aktual = _tanggal(request.form.get("tanggal_pengembalian"))
    kondisi = request.form.get("kondisi_kendaraan", "").strip()
    if not tanggal_aktual or not kondisi or len(kondisi) > 100:
        flash("Tanggal dan kondisi kendaraan wajib diisi dengan benar.", "warning")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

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
            flash("Data pengembalian tidak ditemukan.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))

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
            flash("Data penyewaan terkait tidak ditemukan.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))
        if tanggal_aktual < penyewaan["tanggal_sewa"]:
            connection.rollback()
            flash("Tanggal pengembalian tidak boleh sebelum tanggal sewa.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))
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
            flash("Pengembalian tidak dapat diedit setelah dendanya lunas.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))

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

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Pengembalian",
            tabel_terkait="pengembalian",
            id_referensi=id,
            detail=f"Mengubah data pengembalian ID {id}",
        )
        if tercatat:
            flash("Data pengembalian berhasil diperbarui.", "success")
        else:
            flash(
                "Data pengembalian diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT PENGEMBALIAN:", e)
        flash(f"Gagal memperbarui pengembalian: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("pengembalian.daftar_pengembalian"))


@pengembalian_bp.route("/pengembalian/hapus/<int:id>", methods=["POST"])
def hapus_pengembalian(id):
    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("pengembalian.daftar_pengembalian"))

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
            flash("Data pengembalian tidak ditemukan.", "warning")
            return redirect(url_for("pengembalian.daftar_pengembalian"))

        cursor.execute(
            "SELECT id_denda FROM denda WHERE id_pengembalian = %s",
            (id,),
        )
        if cursor.fetchone():
            connection.rollback()
            flash(
                "Hapus data denda terkait terlebih dahulu sebelum menghapus pengembalian.",
                "warning",
            )
            return redirect(url_for("pengembalian.daftar_pengembalian"))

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

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Pengembalian",
            tabel_terkait="pengembalian",
            id_referensi=id,
            detail=f"Menghapus pengembalian ID {id} dan membuka kembali penyewaan",
        )
        if tercatat:
            flash("Data pengembalian berhasil dihapus.", "success")
        else:
            flash(
                "Pengembalian dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS PENGEMBALIAN:", e)
        flash(f"Gagal menghapus pengembalian: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("pengembalian.daftar_pengembalian"))
