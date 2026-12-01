
from datetime import datetime
from database.database.mongo_connection import get_mongo_connection


def catat_aktivitas(user, aktivitas, tabel_terkait, id_referensi, detail):
    mongo_db = get_mongo_connection()

    if mongo_db is None:
        print("Gagal mencatat aktivitas: MongoDB tidak terhubung.")
        return False

    try:
        data_aktivitas = {
            "user": user,
            "aktivitas": aktivitas,
            "tabel_terkait": tabel_terkait,
            "id_referensi": id_referensi,
            "waktu": datetime.now(),
            "detail": detail
        }

        mongo_db["aktivitas_log"].insert_one(data_aktivitas)

        print("Aktivitas berhasil dicatat ke MongoDB.")
        return True

    except Exception as e:
        print("Gagal mencatat aktivitas MongoDB:", e)
        return False
