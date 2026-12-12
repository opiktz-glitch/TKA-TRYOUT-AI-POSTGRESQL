# Roadmap TKA TryOut AI

Roadmap ini disusun sesuai kondisi aplikasi saat ini sebagai platform **tryout online terbuka untuk semua siswa** (**Vercel + PostgreSQL Neon**).

---

## Sudah Selesai

- [x] **Selaraskan migrasi skema**
  - `scripts/run_migrations.py` mendukung migrasi SQL historis sampai `v06`, dan `backend/db_migrations.py` (`v1–v3`) menyediakan pembaruan skema berversi langsung dari **Pengaturan → Pembaruan Database** lengkap dengan banner peringatan versi.
- [x] **Modul Latihan Siswa terpisah dari Tryout**
  - Pengelolaan Admin & Guru, daftar latihan siswa, pengerjaan berulang, pengacakan soal/pilihan, serta pembahasan tanpa memengaruhi rekap nilai Tryout resmi.
- [x] **Manfaatkan metadata kurikulum soal pada Tryout dan Latihan**
  - [x] Ringkasan sebaran **Materi & Kelas** di `TryoutQuestionPicker`.
  - [x] Analisis kelemahan siswa per **Materi / Sub Materi** & rekomendasi Latihan (`GET /api/student/topic-weakness-analysis` di halaman Riwayat Siswa).
  - [x] Label **Kelas & Materi** pada kartu Daftar Latihan Siswa.
  - [x] Filter **Jenjang / Kelas** pada Daftar Tryout & Latihan Siswa.

---

## Prioritas Utama — Analitik, Laporan & Pengalaman Siswa Online

- [x] **Tingkatkan analitik tryout dan menu Laporan (Admin & Guru)**
  - [x] **Penguasaan per Materi & Sub Materi**: tampilkan kartu materi tersulit di Laporan Admin (dengan filter mapel & kelas) serta rekap akurasi per materi dan label `Kelas · Sub Materi` pada soal tersulit di Laporan Guru.
  - [x] **Filter periode & kelas di Laporan Admin**: tambahkan filter rentang tanggal, mata pelajaran, dan kelas pada `GET /api/admin/reports/overview`.
  - [x] **Ringkasan partisipasi Latihan Mandiri**: tampilkan aktivitas latihan siswa secara terpisah di Laporan Admin tanpa mencampur nilai Tryout resmi.
  - [x] **Cetak / ekspor ringkasan Laporan**: tambahkan tombol Cetak PDF dan Ekspor CSV di halaman Laporan Admin & Guru, dengan query agregasi SQL yang tetap hemat tanpa memuat `image_data`.
- [ ] **Sediakan leaderboard tryout untuk guru**
  - Tampilkan peringkat peserta per paket tryout dengan aturan akses data siswa yang sesuai.
- [ ] **Tingkatkan pengalaman impor soal multi-chunk**
  - Tampilkan progres per potongan dan opsi mengulang bagian yang gagal saat mengimpor dokumen PDF/Word berukuran besar.
- [ ] **Kustomisasi identitas penyelenggara pada laporan** *(opsional saat sudah dipakai sekolah/lembaga)*
  - Pengaturan nama penyelenggara/sekolah, logo, dan identitas penanggung jawab pada laporan cetak/ekspor.

---

## Operasional & Pemeliharaan (Sesuai Kebutuhan)

- [ ] **Pastikan jadwal backup & uji pemulihan PostgreSQL Neon**
  - Verifikasi backup otomatis di dashboard Neon aktif dan uji pemulihan pada branch/database salinan.
- [ ] **Amankan runner tes backend (jika menjalankan tes integrasi PostgreSQL)**
  - Pastikan `backend/scripts/run_tests.ps1` memilih `ENV_FILE=.env.test` dan memvalidasi bahwa database tujuan terisolasi sebelum menulis data.
- [ ] **Perapihan UI minor (bila diperlukan saat pemakaian)**
  - Evaluasi keterbacaan grafik nilai di layar ponsel serta penonjolan tryout prioritas di Dashboard Siswa.

---

## Kriteria Penyelesaian

Untuk setiap item yang dikerjakan:
1. Pastikan tidak mengubah perilaku/akses data di luar cakupan (khususnya pemisahan Latihan dan Tryout resmi serta mode demo read-only).
2. Daftarkan perubahan kolom/index database sebagai migrasi idempoten di `backend/db_migrations.py`.
3. Jalankan `npm run build`, `npm run lint` (pada file frontend yang diubah), `compileall`, dan unit test terkait tanpa error sebelum commit.
