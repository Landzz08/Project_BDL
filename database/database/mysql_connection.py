
import mysql.connector
from mysql.connector import Error
from config.mysql_config import MYSQL_CONFIG


def get_mysql_connection():
    try:
        connection = mysql.connector.connect(**MYSQL_CONFIG)

        if connection.is_connected():
            return connection

    except Error as e:
        print(f"Koneksi MySQL gagal: {e}")

    return None
