
from flask import Flask, render_template
from dotenv import load_dotenv
from routes.kendaraan_routes import kendaraan_bp
from routes.pelanggan_routes import pelanggan_bp
import os

from database.database.mysql_connection import get_mysql_connection
from database.database.mongo_connection import get_mongo_connection

load_dotenv()

app = Flask(__name__)
app.register_blueprint(kendaraan_bp)
app.register_blueprint(pelanggan_bp)
app.secret_key = os.getenv("SECRET_KEY")


@app.route("/")
def dashboard():

    # Data awal dashboard
    total_kendaraan = 0
    total_pelanggan = 0
    total_penyewaan = 0
    total_aktivitas = 0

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
            total_aktivitas = mongo_db["aktivitas_log"].count_documents({})
        except Exception as e:
            print("Gagal mengambil data MongoDB:", e)

    return render_template(
        "dashboard.html",
        total_kendaraan=total_kendaraan,
        total_pelanggan=total_pelanggan,
        total_penyewaan=total_penyewaan,
        total_aktivitas=total_aktivitas
    )


if __name__ == "__main__":
    app.run(debug=True)
