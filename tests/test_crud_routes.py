import unittest
from unittest.mock import MagicMock, patch

from app import app


class CrudRoutesTestCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    @staticmethod
    def make_connection(cursor):
        connection = MagicMock()
        connection.cursor.return_value = cursor
        return connection

    @patch("app.get_mongo_connection", return_value=None)
    @patch("app.get_mysql_connection", return_value=None)
    def test_dashboard_links_to_customer_and_vehicle_pages(
        self, _mysql_connection, _mongo_connection
    ):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/pelanggan", response.data)
        self.assertIn(b"/kendaraan", response.data)

    @patch("routes.pelanggan_routes.get_mysql_connection", return_value=None)
    def test_customer_page_renders_when_database_is_unavailable(
        self, _get_connection
    ):
        response = self.client.get("/pelanggan")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Koneksi MySQL gagal", response.data)

    @patch("routes.kendaraan_routes.get_mysql_connection", return_value=None)
    def test_vehicle_page_renders_when_database_is_unavailable(
        self, _get_connection
    ):
        response = self.client.get("/kendaraan")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Koneksi MySQL gagal", response.data)

    @patch("routes.pelanggan_routes.get_mysql_connection")
    def test_customer_list_is_rendered(self, get_connection):
        cursor = MagicMock()
        cursor.fetchall.return_value = [{
            "id_pelanggan": 1,
            "nama": "Contoh Pelanggan",
            "nik": "1234567890123456",
            "no_telepon": "08123456789",
            "alamat": "Bandung",
            "email": "contoh@example.com",
        }]
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.get("/pelanggan")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Contoh Pelanggan", response.data)
        cursor.execute.assert_called_once()

    @patch("routes.pelanggan_routes.catat_aktivitas", return_value=True)
    @patch("routes.pelanggan_routes.get_mysql_connection")
    def test_customer_create_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.lastrowid = 12
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pelanggan/tambah", data={
            "nama": "Contoh Pelanggan",
            "nik": "1234567890123456",
            "no_telepon": "08123456789",
            "alamat": "Bandung",
            "email": "CONTOH@example.com",
        })

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        self.assertEqual(cursor.execute.call_args.args[1][-1], "contoh@example.com")
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["tabel_terkait"], "pelanggan")
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Tambah Pelanggan")

    @patch("routes.pelanggan_routes.catat_aktivitas", return_value=True)
    @patch("routes.pelanggan_routes.get_mysql_connection")
    def test_ajax_customer_create_returns_json(
        self, get_connection, _log_activity
    ):
        cursor = MagicMock()
        cursor.lastrowid = 13
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.post(
            "/pelanggan/tambah",
            data={
                "nama": "Contoh Pelanggan",
                "nik": "1234567890123456",
                "no_telepon": "08123456789",
                "alamat": "Bandung",
                "email": "contoh@example.com",
            },
            headers={"X-Requested-With": "XMLHttpRequest"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.is_json)
        self.assertTrue(response.json["success"])
        self.assertIn("berhasil ditambahkan", response.json["message"])

    @patch("routes.pelanggan_routes.get_mysql_connection")
    @patch("routes.pelanggan_routes.flash")
    def test_customer_create_rejects_invalid_nik_and_email(
        self, flash_message, get_connection
    ):
        for invalid_data in (
            {"nik": "123456789012345", "email": "user@example.com"},
            {"nik": "1234567890123456", "email": "invalid-email"},
            {"nik": "1234567890123456", "email": "user@domain..com"},
        ):
            with self.subTest(invalid_data=invalid_data):
                response = self.client.post(
                    "/pelanggan/tambah",
                    data={
                        "nama": "Contoh",
                        "nik": invalid_data["nik"],
                        "no_telepon": "08123456789",
                        "alamat": "Bandung",
                        "email": invalid_data["email"],
                    },
                )
                self.assertEqual(response.status_code, 302)

        get_connection.assert_not_called()
        self.assertEqual(flash_message.call_count, 3)

    @patch("routes.pelanggan_routes.get_mysql_connection")
    @patch("routes.pelanggan_routes.flash")
    def test_customer_create_reports_duplicate_nik_or_email(
        self, flash_message, get_connection
    ):
        cursor = MagicMock()
        duplicate_error = Exception("duplicate key")
        duplicate_error.errno = 1062
        cursor.execute.side_effect = duplicate_error
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pelanggan/tambah", data={
            "nama": "Contoh Pelanggan",
            "nik": "1234567890123456",
            "no_telepon": "08123456789",
            "alamat": "Bandung",
            "email": "contoh@example.com",
        })

        self.assertEqual(response.status_code, 302)
        connection.rollback.assert_called_once()
        flash_message.assert_called_once_with(
            "NIK atau email sudah terdaftar.", "danger"
        )

    @patch("routes.pelanggan_routes.catat_aktivitas", return_value=True)
    @patch("routes.pelanggan_routes.get_mysql_connection")
    def test_customer_update_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pelanggan/edit/5", data={
            "nama": "Nama Baru",
            "nik": "1234567890123456",
            "no_telepon": "08123456789",
            "alamat": "Jakarta",
            "email": "baru@example.com",
        })

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Edit Pelanggan")
        self.assertEqual(log_activity.call_args.kwargs["id_referensi"], 5)

    @patch("routes.pelanggan_routes.catat_aktivitas", return_value=True)
    @patch("routes.pelanggan_routes.get_mysql_connection")
    def test_customer_delete_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = ("Contoh Pelanggan",)
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pelanggan/hapus/5")

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Hapus Pelanggan")
        self.assertEqual(log_activity.call_args.kwargs["id_referensi"], 5)

    @patch("routes.kendaraan_routes.get_mysql_connection")
    def test_vehicle_list_is_rendered(self, get_connection):
        cursor = MagicMock()
        cursor.fetchall.return_value = [{
            "id_kendaraan": 2,
            "nomor_polisi": "B 1234 CD",
            "merk": "Toyota",
            "model": "Avanza",
            "jenis": "Mobil",
            "tahun": 2022,
            "harga_sewa_per_hari": 300000,
            "status_kendaraan": "Tersedia",
        }]
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.get("/kendaraan")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"B 1234 CD", response.data)
        cursor.execute.assert_called_once()

    @patch("routes.kendaraan_routes.catat_aktivitas", return_value=True)
    @patch("routes.kendaraan_routes.get_mysql_connection")
    def test_vehicle_create_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.lastrowid = 9
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/kendaraan/tambah", data={
            "nomor_polisi": "B 1234 CD",
            "merk": "Toyota",
            "model": "Avanza",
            "jenis": "Mobil",
            "tahun": "2022",
            "harga_sewa_per_hari": "300000",
        })

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["tabel_terkait"], "kendaraan")
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Tambah Kendaraan")

    @patch("routes.kendaraan_routes.catat_aktivitas", return_value=True)
    @patch("routes.kendaraan_routes.get_mysql_connection")
    def test_vehicle_update_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/kendaraan/edit/9", data={
            "nomor_polisi": "B 1234 CD",
            "merk": "Toyota",
            "model": "Avanza",
            "jenis": "Mobil",
            "tahun": "2022",
            "harga_sewa_per_hari": "300000",
            "status_kendaraan": "Perawatan",
        })

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        self.assertEqual(cursor.execute.call_args.args[1][-2], "Perawatan")
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Edit Kendaraan")

    @patch("routes.kendaraan_routes.catat_aktivitas", return_value=True)
    @patch("routes.kendaraan_routes.get_mysql_connection")
    def test_vehicle_delete_commits_and_logs_activity(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = ("Toyota", "Avanza", "B 1234 CD")
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/kendaraan/hapus/9")

        self.assertEqual(response.status_code, 302)
        connection.commit.assert_called_once()
        log_activity.assert_called_once()
        self.assertEqual(log_activity.call_args.kwargs["aktivitas"], "Hapus Kendaraan")

    @patch("routes.kendaraan_routes.get_mysql_connection")
    @patch("routes.kendaraan_routes.flash")
    def test_vehicle_create_rejects_invalid_type(
        self, flash_message, get_connection
    ):
        response = self.client.post(
            "/kendaraan/tambah",
            data={
                "nomor_polisi": "B 1234 CD",
                "merk": "Toyota",
                "model": "Avanza",
                "jenis": "Pesawat",
                "tahun": "2022",
                "harga_sewa_per_hari": "300000",
            },
        )

        self.assertEqual(response.status_code, 302)
        get_connection.assert_not_called()
        flash_message.assert_called_once_with("Jenis kendaraan tidak valid.", "danger")


class MongoActivityServiceTestCase(unittest.TestCase):
    @patch("services.mongo_service.get_mongo_connection")
    def test_activity_is_inserted_into_activity_log(self, get_mongo_connection):
        from services.mongo_service import catat_aktivitas

        mongo_db = MagicMock()
        get_mongo_connection.return_value = mongo_db

        logged = catat_aktivitas(
            user="Admin",
            aktivitas="Tambah Pelanggan",
            tabel_terkait="pelanggan",
            id_referensi=12,
            detail="Menambahkan pelanggan Contoh",
        )

        self.assertTrue(logged)
        mongo_db["aktivitas_log"].insert_one.assert_called_once()
        document = mongo_db["aktivitas_log"].insert_one.call_args.args[0]
        self.assertEqual(document["aktivitas"], "Tambah Pelanggan")
        self.assertEqual(document["tabel_terkait"], "pelanggan")
        self.assertEqual(document["id_referensi"], 12)


if __name__ == "__main__":
    unittest.main()
