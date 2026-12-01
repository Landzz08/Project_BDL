
from flask import Flask, flash, get_flashed_messages, jsonify, render_template, request
from dotenv import load_dotenv
from routes.kendaraan_routes import kendaraan_bp
from routes.pelanggan_routes import pelanggan_bp
from routes.penyewaan_routes import penyewaan_bp
from routes.pengembalian_routes import pengembalian_bp
from routes.denda_routes import denda_bp
from routes.aktivitas_routes import aktivitas_bp
import os

from database.database.mysql_connection import get_mysql_connection
from database.database.mongo_connection import get_mongo_connection

load_dotenv()

app = Flask(__name__)
app.register_blueprint(kendaraan_bp)
app.register_blueprint(pelanggan_bp)
app.register_blueprint(penyewaan_bp)
app.register_blueprint(pengembalian_bp)
app.register_blueprint(denda_bp)
app.register_blueprint(aktivitas_bp)
app.secret_key = os.getenv("SECRET_KEY") or os.urandom(32)


@app.route("/")
def dashboard():

    # Data awal dashboard
    total_kendaraan = 0
    total_pelanggan = 0
    total_penyewaan = 0
    total_aktivitas = 0
    aktivitas_terbaru = []

    # Mengambil data dari MySQL
    connection = get_mysql_connection()

    if connection:
        try:
            cursor = connection.cursor()

            cursor.execute("SELECT COUNT(*) FROM kendaraan")
            total_kendaraan = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM pelanggan")
            total_pelanggan = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM penyewaan")
            total_penyewaan = cursor.fetchone()[0]

            cursor.close()

        except Exception as e:
            print("Gagal mengambil data MySQL:", e)

        finally:
            connection.close()

    # Mengambil data dari MongoDB
    mongo_db = get_mongo_connection()

    if mongo_db is not None:
        try:
            aktivitas_log = mongo_db["aktivitas_log"]
            total_aktivitas = aktivitas_log.count_documents({})
            aktivitas_terbaru = list(
                aktivitas_log.find({}, {"_id": False})
                .sort("waktu", -1)
                .limit(5)
            )
        except Exception as e:
            print("Gagal mengambil data MongoDB:", e)
            flash("Gagal mengambil ringkasan aktivitas MongoDB.", "warning")

    return render_template(
        "dashboard.html",
        total_kendaraan=total_kendaraan,
        total_pelanggan=total_pelanggan,
        total_penyewaan=total_penyewaan,
        total_aktivitas=total_aktivitas,
        aktivitas_terbaru=aktivitas_terbaru,
    )


@app.after_request
def jsonify_ajax_redirect(response):
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    is_redirect = response.status_code in (301, 302, 303, 307, 308)
    if not is_ajax or request.method != "POST" or not is_redirect:
        return response

    messages = get_flashed_messages(with_categories=True)
    category, message = messages[-1] if messages else (
        "danger",
        "Aksi tidak memberikan hasil.",
    )
    status_code = 200 if category == "success" else 422
    return jsonify({
        "success": category == "success",
        "category": category,
        "message": message,
    }), status_code


if __name__ == "__main__":
    app.run(debug=True)
