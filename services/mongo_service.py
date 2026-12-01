from datetime import datetime
from bson.objectid import ObjectId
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
        return True
    except Exception as e:
        print("Gagal mencatat aktivitas MongoDB:", e)
        return False


def ambil_semua_aktivitas():
    mongo_db = get_mongo_connection()
    if mongo_db is None:
        return []

    try:
        hasil = list(mongo_db["aktivitas_log"].find().sort("waktu", -1))
        for item in hasil:
            item["_id"] = str(item["_id"])
        return hasil
    except Exception as e:
        print("Gagal mengambil data MongoDB:", e)
        return []


def update_aktivitas(aktivitas_id, user, aktivitas, detail):
    mongo_db = get_mongo_connection()
    if mongo_db is None:
        return False

    try:
        result = mongo_db["aktivitas_log"].update_one(
            {"_id": ObjectId(aktivitas_id)},
            {
                "$set": {
                    "user": user,
                    "aktivitas": aktivitas,
                    "detail": detail,
                    "waktu": datetime.now()
                }
            }
        )
        return result.modified_count > 0
    except Exception as e:
        print("Gagal update aktivitas MongoDB:", e)
        return False


def hapus_aktivitas(aktivitas_id):
    mongo_db = get_mongo_connection()
    if mongo_db is None:
        return False

    try:
        result = mongo_db["aktivitas_log"].delete_one({"_id": ObjectId(aktivitas_id)})
        return result.deleted_count > 0
    except Exception as e:
        print("Gagal menghapus aktivitas MongoDB:", e)
        return False