db = db.getSiblingDB("vehicle_rental_db");

db.createCollection("aktivitas_log");

// 1. INSERT (Masukan data)
db.aktivitas_log.insertMany([
  {
    user: "Admin",
    aktivitas: "Tambah Kendaraan",
    tabel_terkait: "kendaraan",
    id_referensi: 1,
    waktu: new Date(),
    detail: "Menambahkan kendaraan Toyota Avanza (DK 1234 AB)"
  },
  {
    user: "Admin",
    aktivitas: "Tambah Pelanggan",
    tabel_terkait: "pelanggan",
    id_referensi: 1,
    waktu: new Date(),
    detail: "Menambahkan pelanggan I Made Aditya"
  }
]);

// 2. UPDATE (Ubah data)
db.aktivitas_log.updateOne(
  { aktivitas: "Tambah Kendaraan", id_referensi: 1 },
  { $set: { detail: "Data kendaraan Toyota Avanza telah diperbarui" } }
);

// 3. DELETE (Hapus data)
db.aktivitas_log.deleteOne(
  { aktivitas: "Tambah Pelanggan", id_referensi: 1 }
);