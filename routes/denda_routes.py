from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.database.mysql_connection import get_mysql_connection
from services.mongo_service import catat_aktivitas

denda_bp = Blueprint("denda", __name__)
STATUS_DENDA = ("Belum Dibayar", "Lunas")


def _jumlah_denda(value):
    try:
        jumlah = Decimal(value)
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
    try:
        id_pengembalian = int(request.form.get("id_pengembalian", ""))
    except ValueError:
        flash("Pilih data pengembalian yang valid.", "warning")
        return redirect(url_for("denda.daftar_denda"))

    jumlah = _jumlah_denda(request.form.get("jumlah_denda", ""))
    status = request.form.get("status_pembayaran", "Belum Dibayar")
    if jumlah is None or status not in STATUS_DENDA:
        flash("Jumlah atau status pembayaran denda tidak valid.", "warning")
        return redirect(url_for("denda.daftar_denda"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("denda.daftar_denda"))

    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO denda
                (id_pengembalian, jumlah_denda, status_pembayaran)
            VALUES (%s, %s, %s)
        """, (id_pengembalian, jumlah, status))
        id_baru = cursor.lastrowid
        connection.commit()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Denda",
            tabel_terkait="denda",
            id_referensi=id_baru,
            detail=f"Menambahkan denda untuk pengembalian ID {id_pengembalian}",
        )
        if tercatat:
            flash("Denda berhasil ditambahkan.", "success")
        else:
            flash(
                "Denda tersimpan, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR TAMBAH DENDA:", e)
        flash(f"Gagal menambahkan denda: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("denda.daftar_denda"))


@denda_bp.route("/denda/edit/<int:id>", methods=["POST"])
def edit_denda(id):
    jumlah = _jumlah_denda(request.form.get("jumlah_denda", ""))
    status = request.form.get("status_pembayaran", "")
    if jumlah is None or status not in STATUS_DENDA:
        flash("Jumlah atau status pembayaran denda tidak valid.", "warning")
        return redirect(url_for("denda.daftar_denda"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("denda.daftar_denda"))

    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT id_denda FROM denda WHERE id_denda = %s", (id,)
        )
        if cursor.fetchone() is None:
            connection.rollback()
            flash("Data denda tidak ditemukan.", "warning")
            return redirect(url_for("denda.daftar_denda"))

        cursor.execute("""
            UPDATE denda
            SET jumlah_denda = %s, status_pembayaran = %s
            WHERE id_denda = %s
        """, (jumlah, status, id))
        connection.commit()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Edit Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Mengubah denda ID {id}; status {status}",
        )
        if tercatat:
            flash("Data denda berhasil diperbarui.", "success")
        else:
            flash(
                "Denda diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR EDIT DENDA:", e)
        flash(f"Gagal memperbarui denda: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("denda.daftar_denda"))


@denda_bp.route("/denda/status/<int:id>", methods=["POST"])
def ubah_status_denda(id):
    status = request.form.get("status_pembayaran", "")
    if status not in STATUS_DENDA:
        flash("Status pembayaran denda tidak valid.", "warning")
        return redirect(url_for("denda.daftar_denda"))

    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("denda.daftar_denda"))

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT id_denda FROM denda WHERE id_denda = %s", (id,))
        if cursor.fetchone() is None:
            connection.rollback()
            flash("Data denda tidak ditemukan.", "warning")
            return redirect(url_for("denda.daftar_denda"))

        cursor.execute("""
            UPDATE denda SET status_pembayaran = %s
            WHERE id_denda = %s
        """, (status, id))
        connection.commit()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Ubah Status Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Status pembayaran denda ID {id} menjadi {status}",
        )
        if tercatat:
            flash("Status pembayaran denda berhasil diperbarui.", "success")
        else:
            flash(
                "Status diperbarui, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR STATUS DENDA:", e)
        flash(f"Gagal memperbarui status denda: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("denda.daftar_denda"))


@denda_bp.route("/denda/hapus/<int:id>", methods=["POST"])
def hapus_denda(id):
    connection = get_mysql_connection()
    if not connection:
        flash("Koneksi MySQL gagal.", "danger")
        return redirect(url_for("denda.daftar_denda"))

    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM denda WHERE id_denda = %s", (id,))
        if cursor.rowcount == 0:
            connection.rollback()
            flash("Data denda tidak ditemukan.", "warning")
            return redirect(url_for("denda.daftar_denda"))
        connection.commit()

        tercatat = catat_aktivitas(
            user="Admin",
            aktivitas="Hapus Denda",
            tabel_terkait="denda",
            id_referensi=id,
            detail=f"Menghapus denda ID {id}",
        )
        if tercatat:
            flash("Data denda berhasil dihapus.", "success")
        else:
            flash(
                "Denda dihapus, tetapi aktivitas gagal dicatat di MongoDB.",
                "warning",
            )
    except Exception as e:
        connection.rollback()
        print("ERROR HAPUS DENDA:", e)
        flash(f"Gagal menghapus denda: {e}", "danger")
    finally:
        connection.close()

    return redirect(url_for("denda.daftar_denda"))
