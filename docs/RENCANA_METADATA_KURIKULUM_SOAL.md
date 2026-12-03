# Rencana Metadata Kurikulum & Auto-Tagging Soal (AI)

## Tujuan

Menandai setiap soal di Bank Soal dengan metadata kurikulum (**Pelajaran → Materi → Sub Materi → Fase & Kelas**) secara otomatis menggunakan AI, sehingga guru tidak perlu mengisi kategori secara manual saat membuat atau mengimpor soal.

## Struktur Metadata (pada `t_question`)

Selain `subject_id` (Mata Pelajaran) yang sudah ada, ditambahkan 4 kolom opsional (`nullable=True`, di-index) di tabel `t_question`:

| Kolom | Tipe | Contoh Nilai | Keterangan |
|---|---|---|---|
| `materi` | `VARCHAR(150)` | `Makhluk Hidup dan Lingkungannya` | Nama Elemen/Materi dari kisi-kisi |
| `sub_materi` | `VARCHAR(150)` | `Ekosistem & Rantai Makanan` | Nama Topik/Sub Materi spesifik |
| `fase` | `VARCHAR(20)` | `Fase A` / `Fase B` / `Fase C` | Fase Kurikulum Merdeka |
| `kelas` | `VARCHAR(30)` | `Kelas 1` s.d. `Kelas 6` (atau `Kelas 5-6`) | Tingkat kelas spesifik sesuai konten soal |

Pemetaan fase mengacu pada `frontend/src/data/panduanSoal.js`:
- **Fase A**: Kelas 1–2
- **Fase B**: Kelas 3–4
- **Fase C**: Kelas 5–6

## Prinsip Keamanan & Performa

1. **Non-blocking & aman untuk data lama**: seluruh kolom baru bersifat `nullable=True`, sehingga soal lama, Tryout, Latihan, dan riwayat nilai tetap utuh.
2. **Simpan soal tidak bergantung pada AI**: untuk input soal manual, soal disimpan ke PostgreSQL terlebih dahulu, lalu auto-tag AI dijalankan asinkron setelah simpan. Jika AI sedang offline/limit, soal tetap tersimpan aman.
3. **Klasifikasi daftar tertutup (*closed-set*)**: backend menyediakan katalog referensi kurikulum resmi agar AI memilih nama Materi/Sub Materi/Fase yang konsisten untuk filter.
4. **Pembaruan skema lewat aplikasi**: penambahan kolom/index dicatat sebagai migrasi berversi di `backend/db_migrations.py` dan dapat dijalankan langsung dari **Pengaturan → Pembaruan Database** (dengan banner peringatan otomatis bila versi database tertinggal).

---

## Tahapan Pengerjaan

### Prasyarat — Versi & Pembaruan Skema Database *(Selesai)*
- [x] Modul migrasi berversi (`backend/db_migrations.py`) dengan penyimpanan versi di `t_app_setting` (`db_schema_version`).
- [x] Endpoint status & update skema (`GET /api/settings/db-schema`, `POST /api/settings/db-schema/update`) khusus `ADMIN`.
- [x] Tab **Pembaruan Database** di Pengaturan Admin & banner peringatan di Dashboard Admin.

### Fase 1 — Fondasi Metadata, Auto-Tag Soal Manual & Batch Data Lama *(Selesai)*
- [x] Tambah kolom `materi`, `sub_materi`, `fase`, `kelas` + index di `backend/models.py`, `backend/schemas.py`, dan migrasi v3 di `backend/db_migrations.py`.
- [x] Buat katalog kurikulum tertutup di backend (`backend/curriculum_catalog.py`, disinkronkan dengan `frontend/src/data/panduanSoal.js`).
- [x] Buat endpoint auto-tag AI per soal (`POST /api/questions/{id}/auto-tag`, dipanggil otomatis di belakang layar setelah simpan soal manual) dan batch (`POST /api/questions/auto-tag-batch`, 15 soal per panggilan AI).
- [x] Tambah tombol **✨ Klasifikasi Otomatis (AI)** di halaman Bank Soal untuk melengkapi soal lama yang metadatanya masih kosong, lengkap dengan indikator progres.
- [x] Tampilkan metadata ringkas di tabel & preview Bank Soal (disederhanakan menjadi 2 baris: menampilkan `Kelas` & `Sub Materi` sejajar dengan `#id · Mapel · Tipe` + badge `Bergambar`, tanpa menampilkan label `Fase A/B/C`).

### Fase 2 — Auto-Tag Langsung saat Generate AI & Impor + Koreksi Opsional *(Selesai)*
- [x] Sertakan `materi`, `sub_materi`, `fase`, dan `kelas` langsung dalam JSON output **Generate Soal AI**, **Impor Dokumen**, dan **Impor Gambar** (tanpa panggilan AI tambahan).
- [x] Sediakan input opsional di modal Edit Soal agar guru dapat mengoreksi hasil tag AI bila diperlukan.

### Fase 3 — Pencarian Kurikulum di Bank Soal & Tryout/Latihan *(Selesai)*
- [x] Gabungkan pencarian `materi`, `sub_materi`, `fase`, dan `kelas` ke dalam kolom pencarian teks (`search`) pada `GET /api/questions`, `GET /api/tryouts/available/questions`, dan `GET /api/practices/question-bank` (tanpa menambah filter dropdown/input terpisah agar UI tetap ringkas).
- [x] Hilangkan tampilan/caption label `Fase A/B/C` pada baris tabel, preview soal, dan `TryoutQuestionPicker` (cukup tampilkan `Kelas` dan `Sub Materi` / `Materi`).
