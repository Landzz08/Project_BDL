from flask import Blueprint, flash, redirect, render_template, request, url_for

from database.database.mongo_connection import get_mongo_connection
from services.mongo_service import (
    ambil_semua_aktivitas,
    catat_aktivitas,
    hapus_aktivitas,
    update_aktivitas,
)

aktivitas_bp = Blueprint("aktivitas", __name__)


@aktivitas_bp.route("/aktivitas")
def daftar_aktivitas():
    mongo_db = get_mongo_connection()
    aktivitas = []

    if mongo_db is None:
        flash("Koneksi MongoDB gagal.", "danger")
    else:
        try:
            aktivitas = ambil_semua_aktivitas()[:200]
        except Exception as e:
            print("ERROR DATA AKTIVITAS:", e)
            flash("Gagal mengambil riwayat aktivitas dari MongoDB.", "danger")

    return render_template("aktivitas.html", aktivitas=aktivitas)


@aktivitas_bp.route("/aktivitas/tambah", methods=["POST"])
def tambah_aktivitas():
    user = request.form.get("user", "Admin").strip() or "Admin"
    aktivitas = request.form.get("aktivitas", "").strip()
    tabel_terkait = request.form.get("tabel_terkait", "umum").strip()
    id_referensi_raw = request.form.get("id_referensi", "").strip()
    detail = request.form.get("detail", "").strip()

    if not aktivitas or not detail:
        flash("Jenis aktivitas dan detail wajib diisi.", "warning")
        return redirect(url_for("aktivitas.daftar_aktivitas"))

    id_referensi = int(id_referensi_raw) if id_referensi_raw.isdigit() else (id_referensi_raw or "-")

    berhasil = catat_aktivitas(user, aktivitas, tabel_terkait, id_referensi, detail)
    if berhasil:
        flash("Aktivitas berhasil ditambahkan ke MongoDB.", "success")
    else:
        flash("Gagal menambahkan aktivitas ke MongoDB.", "danger")

    return redirect(url_for("aktivitas.daftar_aktivitas"))


@aktivitas_bp.route("/aktivitas/edit/<aktivitas_id>", methods=["POST"])
def edit_aktivitas(aktivitas_id):
    user = request.form.get("user", "Admin").strip() or "Admin"
    aktivitas = request.form.get("aktivitas", "").strip()
    detail = request.form.get("detail", "").strip()

    if not aktivitas or not detail:
        flash("Jenis aktivitas dan detail tidak boleh kosong.", "warning")
        return redirect(url_for("aktivitas.daftar_aktivitas"))

    berhasil = update_aktivitas(aktivitas_id, user, aktivitas, detail)
    if berhasil:
        flash("Data aktivitas MongoDB berhasil diperbarui.", "success")
    else:
        flash("Gagal memperbarui data aktivitas MongoDB.", "danger")

    return redirect(url_for("aktivitas.daftar_aktivitas"))


@aktivitas_bp.route("/aktivitas/hapus/<aktivitas_id>", methods=["POST"])
def delete_aktivitas(aktivitas_id):
    berhasil = hapus_aktivitas(aktivitas_id)
    if berhasil:
        flash("Data aktivitas MongoDB berhasil dihapus.", "success")
    else:
        flash("Gagal menghapus data aktivitas MongoDB.", "danger")

    return redirect(url_for("aktivitas.daftar_aktivitas"))