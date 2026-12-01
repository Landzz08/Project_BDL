
USE vehicle_rental_db;

-- DATA KENDARAAN

INSERT INTO kendaraan
(nomor_polisi, merk, model, jenis, tahun,
 harga_sewa_per_hari, status_kendaraan)
VALUES
('DK 1234 AB', 'Toyota', 'Avanza', 'Mobil', 2022, 300000, 'Tersedia'),
('DK 5678 CD', 'Honda', 'Vario 160', 'Motor', 2023, 100000, 'Tersedia'),
('DK 9012 EF', 'Honda', 'Brio', 'Mobil', 2024, 250000, 'Tersedia'),
('DK 3456 GH', 'Yamaha', 'NMAX', 'Motor', 2023, 120000, 'Tersedia'),
('DK 7890 IJ', 'Mitsubishi', 'Xpander', 'Mobil', 2022, 350000, 'Tersedia');

-- DATA PELANGGAN

INSERT INTO pelanggan
(nama, nik, no_telepon, alamat, email)
VALUES
('I Made Aditya', '5101010101010001',
 '081234567890', 'Denpasar, Bali',
 'aditya@gmail.com'),

('I Gusti Ngurah Bagus', '5101010101010002',
 '081234567891', 'Badung, Bali',
 'bagus@gmail.com'),

('I Kadek Putra', '5101010101010003',
 '081234567892', 'Gianyar, Bali',
 'putra@gmail.com');

-- DATA TRANSAKSI CONTOH

INSERT INTO penyewaan
(id_pelanggan, id_kendaraan, tanggal_sewa,
 tanggal_rencana_kembali, total_harga, status_penyewaan)
VALUES
(1, 1, '2026-12-01', '2026-12-04',
 900000, 'Berjalan');

-- UPDATE STATUS KENDARAAN

UPDATE kendaraan
SET status_kendaraan = 'Disewa'
WHERE id_kendaraan = 1;
