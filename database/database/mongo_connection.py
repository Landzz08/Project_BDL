
from pymongo import MongoClient
from config.mongo_config import MONGO_URI, MONGO_DATABASE


def get_mongo_connection():
    try:
        client = MongoClient(
            MONGO_URI,
            serverSelectionTimeoutMS=5000
        )

        client.admin.command("ping")

        return client[MONGO_DATABASE]

    except Exception as e:
        print(f"Koneksi MongoDB gagal: {e}")
        return None
