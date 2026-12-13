# Rencana User Demo Read-Only

## Tujuan

Menyediakan akun demo yang memakai URL, hosting, frontend, dan backend yang sama dengan aplikasi utama. Akun demo dapat melihat fitur yang diizinkan, tetapi tidak dapat mengubah data produksi.

## Rancangan

- Tambahkan role aplikasi khusus `DEMO_VIEWER`.
- Daftarkan role baru pada definisi role backend dan frontend, lalu berikan akses secara eksplisit hanya pada halaman serta endpoint baca yang disetujui.
- Backend memeriksa role dan hanya mengizinkan operasi baca yang disetujui.
- Untuk perlindungan database, backend menggunakan koneksi PostgreSQL read-only untuk request akun demo, sementara request user biasa tetap menggunakan koneksi normal.
- Login demo tidak boleh menulis sesi ke database; gunakan mekanisme token/sesi yang tidak mengubah data produksi.
- Batasi data yang dapat dibaca. Read-only mencegah perubahan, bukan akses ke data sensitif.
- Aksi yang menyimpan jawaban, seperti pengerjaan tryout atau latihan, tetap dinonaktifkan kecuali tersedia mode simulasi terpisah.

## Tahapan

1. **Audit akses** — tentukan halaman dan data yang boleh dilihat; periksa endpoint baca, termasuk endpoint `GET` yang mungkin memiliki efek samping.
2. **Role dan login demo** — tambahkan role `DEMO_VIEWER` dan sesuaikan login agar tidak menulis sesi demo ke database.
3. **Koneksi database read-only** — sediakan koneksi PostgreSQL baca-saja untuk request demo, tanpa mengubah koneksi user biasa.
4. **Pengamanan API** — izinkan endpoint baca yang disetujui dan tolak operasi yang mengubah data.
5. **Penyesuaian tampilan** — sesuaikan menu dan halaman, nonaktifkan aksi, serta tampilkan keterangan mode demo.
6. **Pengujian dan rilis** — verifikasi di staging bahwa akun demo dapat melihat data tetapi tidak dapat mengubahnya, lalu deploy pada URL yang sama.

## Cakupan yang dipilih

- Sumber data: data produksi yang disamarkan pada respons demo.
- Modul: dashboard, bank soal, paket tryout/review, data siswa dan guru, nilai/laporan, serta latihan.
- Kunci jawaban dan pembahasan disembunyikan dari respons akun demo.
- Pengaturan yang mengandung rahasia/kredensial tidak dibuka untuk demo. Status sistem hanya boleh dibuka setelah ditinjau terpisah.
- Aksi yang mengubah data, termasuk pengerjaan tryout/latihan dan perubahan profil, tetap dilarang.

## Temuan audit awal

- `get_student()` di `backend/routers/student.py` dan `get_teacher()` di `backend/routers/teacher.py` membuat profil saat belum ada. Route `GET` profil/dashboard dan beberapa route lain memanggil helper tersebut, sehingga route itu tidak aman untuk koneksi read-only dan tidak boleh langsung masuk allowlist demo.
- `backend/main.py` menjalankan auto-migrasi kolom dan bootstrap saat startup melalui engine utama. Instance aplikasi tetap membutuhkan koneksi tulis untuk startup; koneksi read-only hanya dapat digunakan khusus untuk request demo.
- Login saat ini menyimpan `active_session_id` dan `active_session_expires_at` di database. Akun demo memerlukan alur token tanpa penulisan sesi; logout demo juga tidak boleh memanggil `commit()` untuk mengakhiri sesi persisten.
- Endpoint `GET` pengaturan dapat mengungkap konfigurasi sensitif. Modul pengaturan/backup tidak masuk cakupan demo.
- Hasil route nilai/laporan dan daftar user/siswa/guru perlu ditinjau per-response untuk menyamarkan identitas sebelum dibuka ke demo. Mengganti label/menu saja tidak melindungi data API.

## Kandidat allowlist dan penanganan data

Daftar ini adalah rancangan untuk implementasi, bukan akses yang sudah diberikan. Semua route tetap harus memakai dependency otorisasi demo dan sesi database read-only.

| Modul | Kandidat route baca | Syarat sebelum diizinkan |
|---|---|---|
| Dashboard | `GET /api/admin/dashboard-summary`, `GET /api/admin/live-summary`, `GET /api/admin/reports/overview` | Ubah nama siswa/guru menjadi label demo; hilangkan ID akun, kode siswa, username, dan data yang memungkinkan identifikasi. Ringkasan teacher saat ini dibatasi ke konten milik user yang login, sehingga tidak cocok langsung untuk akun demo kosong. |
| Mata pelajaran & bank soal | `GET /api/subjects`, `GET /api/questions`, `GET /api/questions/{question_id}` | Batasi kolom dan relasi yang dikirim. Jangan kirim `created_by`, kredensial, jawaban benar, atau pembahasan ke tampilan demo umum kecuali cakupannya disetujui khusus. |
| Paket tryout/review | `GET /api/tryouts`, `GET /api/tryouts/{tryout_id}`, `GET /api/tryouts/{tryout_id}/review` | Review saat ini memuat `is_correct` dan `explanation`; hilangkan keduanya untuk viewer demo umum. Jangan mengirim data peserta dari route daftar. |
| Daftar siswa/guru | `GET /api/students`, `GET /api/teachers` | Samarkan nama dan kode/username; sembunyikan ID internal, sekolah, kelas, serta data akun yang tidak diperlukan untuk demonstrasi. |
| Nilai & laporan | `GET /api/teacher/scores`, `GET /api/teacher/reports/{tryout_id}`, `GET /api/tryouts/{tryout_id}/leaderboard`, `GET /api/tryouts/{tryout_id}/item-analysis` | Terapkan pseudonim yang konsisten dalam satu respons, hapus ID/kode/username, dan tinjau nilai serta waktu pengerjaan sebagai data sensitif. Route nilai guru saat ini hanya mengembalikan tryout milik guru login; jangan mengubah filternya menjadi global tanpa kebijakan khusus. |
| Latihan (pengelolaan) | `GET /api/practices`, `GET /api/practices/{practice_id}/review`, `GET /api/practices/{practice_id}/attempts`, `GET /api/practices/question-bank`, `GET /api/subjects` | Review memuat jawaban benar/pembahasan dan riwayat memuat identitas siswa; terapkan penyaringan yang sama seperti bank soal dan nilai. |

### Route yang tidak boleh masuk allowlist awal

- Semua `POST`, `PUT`, `PATCH`, dan `DELETE`, termasuk aksi pemilihan soal acak, mulai/mengerjakan/menyimpan jawaban tryout atau latihan, submit, arsip, dan perubahan profil.
- Route `GET` profil/dashboard/attempt siswa atau profil guru yang memanggil helper pembuatan profil otomatis.
- `GET /api/questions/{question_id}/image` sampai pemanggilan `with_for_update()` di route dihapus atau diganti dengan pembacaan biasa; row lock tidak cocok untuk transaksi read-only.
- Route pengaturan, backup, status jaringan, dan route lain di luar modul yang dipilih.
- `GET /api/questions/find-duplicates` tidak diperlukan untuk UI demo; route ini juga belum memakai dependency autentikasi/role, sehingga tidak boleh dijadikan bagian dari kebijakan akses demo.

### Catatan implementasi allowlist

- Jangan menerapkan aturan “semua GET boleh”. Gunakan allowlist per method dan path, serta audit efek samping setiap route.
- Dashboard admin dapat dipakai untuk demo setelah responsnya dibersihkan. Dashboard guru tidak dapat dipakai langsung karena query dibatasi ke `created_by == current_user.id`; solusi perlu endpoint ringkasan demo yang eksplisit dan read-only, bukan mengubah filter user biasa.
- Pseudonim dan penghapusan field harus dilakukan di backend sebelum respons dikirim. Penyembunyian kolom di UI bukan penyamaran data.
- Keputusan produk: respons bank soal/tryout/latihan untuk demo harus menyembunyikan kunci jawaban dan pembahasan.

## Catatan

- Menyembunyikan tombol di frontend hanya untuk UX; backend dan database tetap harus menegakkan pembatasan.
- Akun PostgreSQL read-only tidak otomatis berlaku per akun aplikasi jika semua request menggunakan koneksi database yang sama. Backend perlu memilih koneksi sesuai role pengguna.
- Role yang digunakan saat ini didefinisikan di `backend/roles.py` dan `frontend/src/constants/roles.js`, termasuk role `DEMO_VIEWER`.
- Jangan jalankan tes yang dapat menulis ke database produksi. Gunakan staging atau database tes yang terisolasi.
- Perapihan konstanta role tidak memerlukan tes database. Perubahan akses demo nantinya memerlukan tes otorisasi dan database read-only yang diarahkan ke database tes/staging terisolasi; jangan jalankan tes tulis terhadap produksi.

## Status implementasi dan persiapan aktivasi

Implementasi awal role, login tanpa sesi persisten, allowlist API demo, redaksi respons, dan halaman viewer sudah tersedia. Koneksi `DEMO_DATABASE_URL` berhasil tersambung sebagai user berbeda. Dengan persetujuan pengguna, grant `SELECT` terbatas diterapkan ke tabel yang dipetakan; verifikasi memastikan tidak ada hak tulis, akses ke `t_app_setting`/`t_notification`, atau akses `t_user.password_hash` dan kolom sesi. Pemeriksaan grant hanya memakai katalog dan query `LIMIT 0`, tanpa mengambil baris data.

`DEMO_SECRET_KEY` acak sudah dibuat di `.env` lokal. Akun uji `demo_viewer` dengan role `DEMO_VIEWER` sudah dibuat pada database staging terisolasi dari `.env.test`. Role PostgreSQL staging `demo_reader_test` telah dibuat dengan grant baca terbatas dan diuji.

Hasil uji staging:

- Login akun demo berhasil dan menghasilkan token dengan klaim role `DEMO_VIEWER`.
- Token demo tidak memiliki klaim `sid`.
- Endpoint baca allowlist `/api/questions` dapat dijangkau.
- Respons JSON staging tidak memuat field `is_correct` atau `explanation`.
- `POST /api/questions` ditolak oleh middleware demo dengan status `403`.
- PostgreSQL staging menolak percobaan `INSERT` melalui koneksi demo.
- User demo staging tidak dapat membaca `password_hash`, `t_app_setting`, atau `t_notification`.

Password akun uji diberikan oleh pengguna saat pembuatan dan tidak disimpan ke repository atau dokumen. Environment hosting masih perlu menerima `DEMO_DATABASE_URL` dan `DEMO_SECRET_KEY` yang sesuai dengan database demo; staging lokal tidak membuktikan konfigurasi hosting sudah benar.

Uji lokal browser sudah berhasil:

- Backend uji berjalan dengan `.env.test` pada port lokal `8001`.
- Frontend dev diarahkan ke backend uji pada port `8001`.
- Akun `demo_viewer` berhasil login dan dialihkan ke portal demo.
- Dashboard dan portal bank soal terbuka pada viewport desktop `1366×768`.
- Modul bank soal menampilkan keadaan kosong karena staging uji belum berisi data soal.
- Uji ini menggunakan database staging terisolasi, bukan database produksi lokal.
- Modul paket tryout, latihan siswa, data guru, dan nilai juga berhasil dijangkau melalui navigasi demo.
- Database staging uji masih kosong pada modul yang bersangkutan, sehingga halaman menampilkan keadaan kosong yang jelas.
- Halaman laporan berhasil dimuat pada desktop dan menampilkan ringkasan kosong/stabil.
- Logout demo melalui API berhasil dan tidak mengubah sesi persisten database.
- Server frontend/backend uji dihentikan setelah pemeriksaan selesai.

Sebelum membuat atau mengaktifkan akun demo:

1. Siapkan role PostgreSQL khusus demo yang berbeda dari role `DATABASE_URL`; berikan `USAGE` pada schema dan `SELECT` hanya pada tabel yang dibutuhkan oleh route allowlist. Jangan jadikan role ini pemilik tabel atau berikan hak tulis.
2. Berikan hak `SELECT` per kolom pada `t_user` hanya untuk kolom profil yang diperlukan (`id`, `username`, `full_name`, `role`, `is_active`); jangan beri hak baca pada `password_hash` atau kolom sesi.
3. Atur `DEMO_SECRET_KEY` sebagai secret acak minimal 32 karakter, berbeda dari `SECRET_KEY`. Token demo ditandatangani dengan secret ini sehingga koneksi demo tidak perlu membaca `t_app_setting`. Buat nilainya dengan `python -c "import secrets; print(secrets.token_urlsafe(64))"` dan simpan hanya di konfigurasi lokal/hosting.
4. Atur `DEMO_DATABASE_URL` dan `DEMO_SECRET_KEY` secara rahasia pada environment hosting. Backend menolak user PostgreSQL yang sama dengan koneksi utama; login demo ditolak jika salah satu konfigurasi belum tersedia, tanpa fallback ke `DATABASE_URL`.
5. Buat akun uji melalui **Kelola User → Tambah User** dengan role `DEMO_VIEWER` pada staging.
6. Verifikasi pada staging terisolasi bahwa route yang diizinkan berfungsi, route lain dan operasi tulis ditolak, respons tidak mengandung identitas/kunci/pembahasan, serta PostgreSQL menolak penulisan dengan role demo.

### Grant minimum untuk endpoint demo saat ini

Pemetaan kode menunjukkan endpoint demo saat ini memerlukan akses baca ke tabel berikut. Pemeriksaan katalog mengonfirmasi tabel-tabel ini ada di schema `public`. Perintah berikut sudah diterapkan setelah persetujuan pengguna; dicantumkan sebagai catatan audit, bukan migration aplikasi:

```sql
GRANT USAGE ON SCHEMA public TO demo_reader;

GRANT SELECT ON TABLE
    public.t_student,
    public.t_teacher,
    public.t_subject,
    public.t_question,
    public.t_question_option,
    public.t_tryout,
    public.t_tryout_question,
    public.t_attempt,
    public.t_answer,
    public.t_result,
    public.t_practice,
    public.t_practice_question,
    public.t_practice_attempt
TO demo_reader;

GRANT SELECT (id, username, full_name, role, is_active)
ON TABLE public.t_user
TO demo_reader;
```

Pada penerapan ini nama role diambil dari `DEMO_DATABASE_URL`; script audit di atas tidak perlu dijalankan ulang. Jangan menambahkan `t_app_setting`, `t_notification`, atau `GRANT SELECT ON ALL TABLES`. Hak baca tabel soal/attempt mencakup data mentah (termasuk kunci/pembahasan); redaksi hanya melindungi respons aplikasi, bukan sesi SQL langsung. URL/kredensial database tidak boleh dikirim ke frontend atau akun demo.

Transaksi request demo juga ditandai `READ ONLY` oleh backend. Ini lapisan tambahan, bukan pengganti hak `SELECT` saja dan pembatasan row-level security di PostgreSQL.

Hak `SELECT` tidak menyamarkan data di dalam database: backend membaca data yang diizinkan dan redaksi hanya berlaku pada respons API. Query profil user di endpoint demo hanya mengambil kolom yang dibutuhkan. Pertahankan grant per kolom dan uji menggunakan role PostgreSQL demo sebelum mengaktifkan akun.

## Rekomendasi Pengembangan Demo Selanjutnya

Untuk mendukung fase **Multi-Tenant** dan etalase dari **`pojokberkah.online/tryout/`**, arah pengembangan `DEMO_VIEWER` yang direkomendasikan adalah:

1. **Pisahkan data demo ke organisasi/database khusus demo (data contoh terisolasi):**
   - Jangan mengandalkan penyamaran data produksi sekolah asli. Sediakan organisasi khusus `Demo` atau database terpisah (`DEMO_DATABASE_URL`) yang hanya berisi data contoh (*seed*: ~15–20 soal contoh, 1–2 paket Tryout & Latihan, dan beberapa hasil simulasi dummy) agar tidak ada risiko kebocoran data sekolah asli dan nama/kelas contoh terlihat realistis.
2. **Tombol "Coba Mode Demo" satu klik di `/login` (opsional untuk publik):**
   - Jika demo dibuka untuk calon sekolah/pengunjung `pojokberkah.online`, sediakan endpoint `POST /api/auth/demo-login` (dengan rate-limit + JWT berumur pendek, mis. 30 menit) dan tombol satu klik di `/login` tanpa perlu mengetik username/password manual.
3. **Tambahkan pratinjau layar ujian siswa (simulasi read-only):**
   - Selain 8 menu sisi Admin/Guru di `DemoViewerPage`, tambahkan 1 halaman simulasi tampilan pengerjaan soal siswa (memakai soal contoh tanpa menulis ke database) agar calon sekolah bisa langsung melihat pengalaman ujian siswanya.
4. **Pertahankan pembatasan ketat untuk fitur sensitif & berbiaya:**
   - Tetap blokir AI generate, ekspor/unduh massal, dan seluruh tab Pengaturan (`AI`, `Keamanan`, `Database`, `Backup`, `Log Aktivitas`) serta tabel PII/organisasi (`t_org_application`, `t_join_request`, `t_email_outbox`, `t_org_invite`, `t_audit_log`).
