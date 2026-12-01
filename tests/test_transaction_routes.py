import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app import app


class TransactionRoutesTestCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    @staticmethod
    def make_connection(cursor):
        connection = MagicMock()
        connection.cursor.return_value = cursor
        return connection

    @patch("routes.penyewaan_routes.get_mysql_connection")
    def test_rental_page_renders(self, get_connection):
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.get("/penyewaan")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Data Penyewaan", response.data)
        self.assertIn(b"Riwayat Aktivitas", response.data)

    @patch("routes.pengembalian_routes.get_mysql_connection")
    def test_return_page_renders(self, get_connection):
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.get("/pengembalian")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Data Pengembalian", response.data)
        self.assertIn(b"Data Denda", response.data)

    @patch("routes.denda_routes.get_mysql_connection")
    def test_fine_page_renders(self, get_connection):
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        get_connection.return_value = self.make_connection(cursor)

        response = self.client.get("/denda")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Data Denda", response.data)
        self.assertIn(b"Riwayat Aktivitas", response.data)

    @patch("routes.penyewaan_routes.catat_aktivitas", return_value=True)
    @patch("routes.penyewaan_routes.get_mysql_connection")
    def test_rental_create_calculates_price_and_marks_vehicle_rented(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "status_kendaraan": "Tersedia",
            "harga_sewa_per_hari": Decimal("100000"),
        }
        cursor.lastrowid = 15
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/penyewaan/tambah", data={
            "id_pelanggan": "3",
            "id_kendaraan": "8",
            "tanggal_sewa": "2026-12-01",
            "tanggal_rencana_kembali": "2026-12-04",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            cursor.execute.call_args_list[1].args[1][-1], Decimal("300000")
        )
        self.assertIn(
            "UPDATE kendaraan",
            cursor.execute.call_args_list[2].args[0],
        )
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.penyewaan_routes.catat_aktivitas", return_value=True)
    @patch("routes.penyewaan_routes.get_mysql_connection")
    def test_rental_update_changes_vehicle_statuses(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id_kendaraan": 8, "status_penyewaan": "Berjalan"},
            {
                "status_kendaraan": "Tersedia",
                "harga_sewa_per_hari": Decimal("80000"),
            },
        ]
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/penyewaan/edit/15", data={
            "id_pelanggan": "3",
            "id_kendaraan": "9",
            "tanggal_sewa": "2026-12-01",
            "tanggal_rencana_kembali": "2026-12-03",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(cursor.execute.call_count, 5)
        self.assertIn("Tersedia", cursor.execute.call_args_list[3].args[0])
        self.assertIn("Disewa", cursor.execute.call_args_list[4].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.penyewaan_routes.catat_aktivitas", return_value=True)
    @patch("routes.penyewaan_routes.get_mysql_connection")
    def test_rental_delete_releases_vehicle(self, get_connection, log_activity):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id_kendaraan": 8,
            "status_penyewaan": "Berjalan",
        }
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/penyewaan/hapus/15")

        self.assertEqual(response.status_code, 302)
        self.assertIn("DELETE FROM penyewaan", cursor.execute.call_args_list[1].args[0])
        self.assertIn("Tersedia", cursor.execute.call_args_list[2].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.pengembalian_routes.catat_aktivitas", return_value=True)
    @patch("routes.pengembalian_routes.get_mysql_connection")
    def test_return_create_calculates_fine_and_closes_rental(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {
                "id_kendaraan": 8,
                "tanggal_sewa": date(2026, 12, 1),
                "tanggal_rencana_kembali": date(2026, 12, 4),
                "status_penyewaan": "Berjalan",
            },
            {"tarif_denda_per_hari": Decimal("50000")},
        ]
        cursor.lastrowid = 22
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pengembalian/tambah", data={
            "id_penyewaan": "15",
            "tanggal_pengembalian": "2026-12-06",
            "kondisi_kendaraan": "Baik",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(cursor.execute.call_args_list[-1].args[1], (22, Decimal("100000")))
        self.assertIn("status_penyewaan = 'Selesai'", cursor.execute.call_args_list[3].args[0])
        self.assertIn("Tersedia", cursor.execute.call_args_list[4].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.pengembalian_routes.catat_aktivitas", return_value=True)
    @patch("routes.pengembalian_routes.get_mysql_connection")
    def test_return_update_recalculates_existing_unpaid_fine(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id_penyewaan": 15},
            {
                "tanggal_sewa": date(2026, 12, 1),
                "tanggal_rencana_kembali": date(2026, 12, 4),
            },
            {"tarif_denda_per_hari": Decimal("50000")},
            {"status_pembayaran": "Belum Dibayar"},
        ]
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pengembalian/edit/22", data={
            "tanggal_pengembalian": "2026-12-05",
            "kondisi_kendaraan": "Baik",
        })

        self.assertEqual(response.status_code, 302)
        self.assertIn("UPDATE denda", cursor.execute.call_args_list[-1].args[0])
        self.assertEqual(cursor.execute.call_args_list[-1].args[1][0], Decimal("50000"))
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.pengembalian_routes.catat_aktivitas", return_value=True)
    @patch("routes.pengembalian_routes.get_mysql_connection")
    def test_return_delete_reopens_rental_when_no_fine_exists(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id_penyewaan": 15},
            None,
            {"id_kendaraan": 8},
        ]
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pengembalian/hapus/22")

        self.assertEqual(response.status_code, 302)
        self.assertIn("DELETE FROM pengembalian", cursor.execute.call_args_list[3].args[0])
        self.assertIn("status_penyewaan = 'Berjalan'", cursor.execute.call_args_list[4].args[0])
        self.assertIn("Disewa", cursor.execute.call_args_list[5].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.pengembalian_routes.get_mysql_connection")
    def test_return_delete_is_blocked_when_fine_exists(self, get_connection):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id_penyewaan": 15},
            {"id_denda": 5},
        ]
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/pengembalian/hapus/22", follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Hapus data denda terkait terlebih dahulu", response.data)
        connection.commit.assert_not_called()

    @patch("routes.denda_routes.catat_aktivitas", return_value=True)
    @patch("routes.denda_routes.get_mysql_connection")
    def test_fine_create_logs_activity(self, get_connection, log_activity):
        cursor = MagicMock()
        cursor.lastrowid = 7
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/denda/tambah", data={
            "id_pengembalian": "22",
            "jumlah_denda": "100000",
            "status_pembayaran": "Belum Dibayar",
        })

        self.assertEqual(response.status_code, 302)
        self.assertIn("INSERT INTO denda", cursor.execute.call_args.args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.denda_routes.catat_aktivitas", return_value=True)
    @patch("routes.denda_routes.get_mysql_connection")
    def test_fine_update_logs_activity(self, get_connection, log_activity):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"id_denda": 7}
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/denda/edit/7", data={
            "jumlah_denda": "100000",
            "status_pembayaran": "Lunas",
        })

        self.assertEqual(response.status_code, 302)
        self.assertIn("UPDATE denda", cursor.execute.call_args_list[1].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.denda_routes.catat_aktivitas", return_value=True)
    @patch("routes.denda_routes.get_mysql_connection")
    def test_fine_payment_status_can_be_changed_with_ajax(
        self, get_connection, log_activity
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"id_denda": 7}
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post(
            "/denda/status/7",
            data={"status_pembayaran": "Lunas"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["success"])
        self.assertIn("UPDATE denda", cursor.execute.call_args_list[1].args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.denda_routes.catat_aktivitas", return_value=True)
    @patch("routes.denda_routes.get_mysql_connection")
    def test_fine_delete_logs_activity(self, get_connection, log_activity):
        cursor = MagicMock()
        cursor.rowcount = 1
        connection = self.make_connection(cursor)
        get_connection.return_value = connection

        response = self.client.post("/denda/hapus/7")

        self.assertEqual(response.status_code, 302)
        self.assertIn("DELETE FROM denda", cursor.execute.call_args.args[0])
        connection.commit.assert_called_once()
        log_activity.assert_called_once()

    @patch("routes.aktivitas_routes.get_mongo_connection")
    def test_activity_page_lists_mongo_logs(self, get_mongo_connection):
        log_cursor = MagicMock()
        log_cursor.sort.return_value = log_cursor
        log_cursor.limit.return_value = [{
            "user": "Admin",
            "aktivitas": "Tambah Penyewaan",
            "tabel_terkait": "penyewaan",
            "id_referensi": 15,
            "detail": "Penyewaan baru",
        }]
        mongo_db = MagicMock()
        mongo_db.__getitem__.return_value.find.return_value = log_cursor
        get_mongo_connection.return_value = mongo_db

        response = self.client.get("/aktivitas")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Tambah Penyewaan", response.data)
        self.assertIn(b"Riwayat Aktivitas", response.data)


if __name__ == "__main__":
    unittest.main()
