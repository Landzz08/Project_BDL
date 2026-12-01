
-- ==========================================
-- VEHICLE RENTAL MANAGEMENT SYSTEM
-- DATABASE: vehicle_rental_db
-- ==========================================

CREATE DATABASE IF NOT EXISTS vehicle_rental_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE vehicle_rental_db;

-- ==========================================
-- 1. TABEL KENDARAAN
-- ==========================================

CREATE TABLE IF NOT EXISTS kendaraan (
    id_kendaraan INT AUTO_INCREMENT PRIMARY KEY,
    nomor_polisi VARCHAR(15) NOT NULL UNIQUE,
    merk VARCHAR(50) NOT NULL,
    model VARCHAR(50) NOT NULL,
    jenis ENUM('Mobil', 'Motor') NOT NULL,
    tahun YEAR NOT NULL,
    harga_sewa_per_hari DECIMAL(12,2) NOT NULL,
    status_kendaraan ENUM('Tersedia', 'Disewa', 'Perawatan')
        NOT NULL DEFAULT 'Tersedia',

    CONSTRAINT chk_harga_kendaraan
        CHECK (harga_sewa_per_hari > 0)
) ENGINE=InnoDB;

ALTER TABLE kendaraan
    MODIFY status_kendaraan ENUM('Tersedia', 'Disewa', 'Perawatan')
    NOT NULL DEFAULT 'Tersedia';

-- ==========================================
-- 2. TABEL PELANGGAN
-- ==========================================

CREATE TABLE IF NOT EXISTS pelanggan (
    id_pelanggan INT AUTO_INCREMENT PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    nik VARCHAR(20) NOT NULL UNIQUE,
    no_telepon VARCHAR(20) NOT NULL,
    alamat TEXT NOT NULL,
    email VARCHAR(100) UNIQUE
) ENGINE=InnoDB;

-- ==========================================
-- 3. TABEL PENYEWAAN
-- ==========================================

CREATE TABLE IF NOT EXISTS penyewaan (
    id_penyewaan INT AUTO_INCREMENT PRIMARY KEY,
    id_pelanggan INT NOT NULL,
    id_kendaraan INT NOT NULL,
    tanggal_sewa DATE NOT NULL,
    tanggal_rencana_kembali DATE NOT NULL,
    tanggal_pengembalian DATE DEFAULT NULL,
    total_harga DECIMAL(12,2) NOT NULL,
    status_penyewaan ENUM('Berjalan', 'Selesai')
        NOT NULL DEFAULT 'Berjalan',

    CONSTRAINT fk_sewa_pelanggan
        FOREIGN KEY (id_pelanggan)
        REFERENCES pelanggan(id_pelanggan)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT fk_sewa_kendaraan
        FOREIGN KEY (id_kendaraan)
        REFERENCES kendaraan(id_kendaraan)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_tanggal_sewa
        CHECK (tanggal_rencana_kembali > tanggal_sewa),

    CONSTRAINT chk_total_harga
        CHECK (total_harga >= 0),

    INDEX idx_sewa_status (status_penyewaan),
    INDEX idx_sewa_tanggal (tanggal_sewa)
) ENGINE=InnoDB;

-- ==========================================
-- 4. TABEL PENGEMBALIAN
-- ==========================================

CREATE TABLE IF NOT EXISTS pengembalian (
    id_pengembalian INT AUTO_INCREMENT PRIMARY KEY,
    id_penyewaan INT NOT NULL UNIQUE,
    tanggal_pengembalian DATE NOT NULL,
    kondisi_kendaraan VARCHAR(100) NOT NULL,
    keterlambatan_hari INT NOT NULL DEFAULT 0,
    total_denda DECIMAL(12,2) NOT NULL DEFAULT 0,

    CONSTRAINT fk_pengembalian_sewa
        FOREIGN KEY (id_penyewaan)
        REFERENCES penyewaan(id_penyewaan)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_keterlambatan
        CHECK (keterlambatan_hari >= 0),

    CONSTRAINT chk_total_denda
        CHECK (total_denda >= 0)
) ENGINE=InnoDB;

-- ==========================================
-- 5. TABEL DENDA
-- ==========================================

CREATE TABLE IF NOT EXISTS denda (
    id_denda INT AUTO_INCREMENT PRIMARY KEY,
    id_pengembalian INT NOT NULL UNIQUE,
    jumlah_denda DECIMAL(12,2) NOT NULL DEFAULT 0,
    status_pembayaran ENUM('Belum Dibayar', 'Lunas')
        NOT NULL DEFAULT 'Belum Dibayar',

    CONSTRAINT fk_denda_pengembalian
        FOREIGN KEY (id_pengembalian)
        REFERENCES pengembalian(id_pengembalian)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_jumlah_denda
        CHECK (jumlah_denda >= 0)
) ENGINE=InnoDB;

-- ==========================================
-- 6. TABEL PENGATURAN
-- ==========================================

CREATE TABLE IF NOT EXISTS pengaturan (
    id_pengaturan INT AUTO_INCREMENT PRIMARY KEY,
    tarif_denda_per_hari DECIMAL(12,2) NOT NULL,
    updated_at DATETIME NOT NULL
        DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT chk_tarif_denda
        CHECK (tarif_denda_per_hari >= 0)
) ENGINE=InnoDB;

-- ==========================================
-- DATA AWAL PENGATURAN
-- ==========================================

INSERT INTO pengaturan (tarif_denda_per_hari)
VALUES (50000);
