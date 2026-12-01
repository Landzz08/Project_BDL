
from database.database.mysql_connection import get_mysql_connection
from database.database.mongo_connection import get_mongo_connection


print("================================")
print("   TEST KONEKSI DATABASE")
print("================================")

# TEST MYSQL
print("\n1. Menguji koneksi MySQL...")

mysql_conn = get_mysql_connection()

if mysql_conn:
    try:
        cursor = mysql_conn.cursor()
        cursor.execute("SELECT DATABASE()")
        result = cursor.fetchone()

        print("MySQL berhasil terhubung!")
        print("Database:", result[0])

        cursor.close()
    finally:
        mysql_conn.close()
else:
    print("MySQL gagal terhubung!")


# TEST MONGODB
print("\n2. Menguji koneksi MongoDB...")

mongo_db = get_mongo_connection()

if mongo_db is not None:
    print("MongoDB berhasil terhubung!")
    print("Database:", mongo_db.name)
    print("Collections:", mongo_db.list_collection_names())
else:
    print("MongoDB gagal terhubung!")

print("\n================================")
print("       PENGUJIAN SELESAI")
print("================================")
