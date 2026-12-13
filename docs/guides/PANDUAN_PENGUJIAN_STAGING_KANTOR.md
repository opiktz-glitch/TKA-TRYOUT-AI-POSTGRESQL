# Panduan Alur & Pengujian Staging TKA TryOut AI (Server Kantor)

Dokumen ini menjelaskan fungsi dan alur lengkap masing-masing tautan utama pada server pengujian staging (`https://tryouttes.rumahzafira.online`) untuk memverifikasi fitur Multi-Tenant (Tahap 0–8).

---

## 1. Halaman Masuk (`/login`)

- **URL:** https://tryouttes.rumahzafira.online/login
- **Fungsi:** Pintu masuk utama untuk seluruh pengguna yang sudah memiliki akun (Pengguna Umum, Siswa Sekolah, Guru, Admin Organisasi, maupun Super Admin).

### Alur Kerja
1. Pengguna mengisi **Username atau Email** dan **Kata Sandi**.
2. Jika sebelumnya pengguna membuka tautan internal saat belum login (mis. `/organizations` atau `/student/tryouts`), URL otomatis membawa parameter `?next=...` (disanitasi hanya menerima path internal) lalu mengarahkan kembali ke halaman tujuan setelah login berhasil.
3. Setelah masuk, sistem mengarahkan sesuai peran:
   - **Siswa / Pengguna Umum:** Dashboard siswa, daftar Tryout (`/student/tryouts`), Latihan Mandiri (`/student/practices`), Riwayat Nilai (`/student/history`), Status Keanggotaan Organisasi (`/organizations`), dan Profil + Privasi (`/student/profile`).
   - **Guru:** Dashboard guru, Bank Soal, Paket Tryout, Latihan, Kelas & Penugasan (`/classes`), Katalog Publik (`/katalog`), Pengaturan Organisasi (`/organizations`), Laporan, dan Profil (`/teacher/profile`).
   - **Admin Organisasi:** Seluruh akses Guru ditambah kelola Anggota, Kode Gabung, Kebijakan Gabung, Undangan Guru/Siswa, serta pantau Kuota AI Harian di `/organizations`.
   - **Super Admin:** Seluruh akses di atas ditambah Moderasi Pengajuan Organisasi, Daftar & Kuota AI Semua Organisasi, Moderasi Konten Publik (`/organizations`), serta Pengaturan Sistem/Database/Backup (`/admin/settings`).
4. **Tautan pendukung dari halaman Login:**
   - **Daftar Akun** → `/register`
   - **Lupa Kata Sandi** → `/lupa-password` (mengirim tautan reset ke email untuk akun yang memiliki email)
   - **Bantuan / Syarat / Privasi** → `/bantuan`, `/syarat`, `/privasi`

---

## 2. Katalog Publik (`/katalog`)

- **URL:** https://tryouttes.rumahzafira.online/katalog
- **Fungsi:** Etalase terbuka berisi paket **Tryout** dan **Latihan Mandiri** berstatus `PUBLIC` yang telah disetujui moderasi Super Admin. Dapat diakses **tanpa login** maupun **setelah login**.

### Alur Kerja Berdasarkan Status Pengunjung
1. **Belum login (Tamu):**
   - Dapat menyaring berdasarkan tipe (**Semua**, **Paket Tryout**, **Latihan Mandiri**) dan mencari judul paket.
   - Melihat ringkasan paket: judul, mata pelajaran, jumlah soal, durasi, tanggal terbit, dan nama organisasi pembuat.
   - Tombol aksi mengarah ke **Daftar untuk Mengerjakan** (`/register`) atau tombol **Masuk** (`/login`) di kanan atas.
2. **Sudah login sebagai Siswa / Pengguna Umum:**
   - Tombol aksi berubah menjadi **Kerjakan Paket**, langsung menuju daftar Tryout (`/student/tryouts`) atau Latihan (`/student/practices`).
3. **Sudah login sebagai Guru / Admin Organisasi:**
   - Tombol aksi berubah menjadi **Salin ke Bank Organisasi** (*clone*).
   - Saat diklik, seluruh soal dan struktur paket disalin sebagai **draft** milik organisasi sendiri agar dapat diedit, dijadwalkan, atau ditugaskan ke kelas sendiri tanpa mengubah paket asli.

---

## 3. Daftar Akun Baru (`/register`)

- **URL:** https://tryouttes.rumahzafira.online/register
- **Fungsi:** Pendaftaran mandiri untuk **Pengguna Umum** (belajar mandiri di organisasi `Umum Platform`) atau **Siswa Sekolah/Bimbel** yang sudah diberi **Kode Gabung** oleh gurunya.

### Alur Kerja
1. Pengguna mengisi **Nama Lengkap**, **Email**, **Username** (opsional/otomatis), **Kata Sandi**, serta menyelesaikan verifikasi keamanan (Cloudflare Turnstile bila diaktifkan di `.env`).
2. **Opsional — Kode Gabung Sekolah/Bimbel:**
   - **Jika dikosongkan:** akun masuk ke organisasi **Umum Platform** dan dapat mengerjakan konten publik.
   - **Jika diisi kode 8 karakter dari sekolah:**
     - Kebijakan `Otomatis Diterima` (`AUTO`) → langsung bergabung ke sekolah tersebut.
     - Kebijakan `Perlu Persetujuan` (`APPROVAL`) → akun tetap dibuat di Platform dan permintaan gabung masuk ke antrean Admin/Guru sekolah di `/organizations`.
3. **Verifikasi Email:**
   - Sistem membuat token verifikasi dan memasukkan email ke antrean (`t_email_outbox`).
   - Sebelum email diverifikasi, banner pengingat muncul di atas halaman dan akses mulai/submit tryout dibatasi (siswa buatan admin sekolah tanpa email tidak terkena kewajiban ini).
   - Setelah klik tautan verifikasi (`/verifikasi-email?token=...`), akun aktif penuh.
4. **Langkah Lanjutan Setelah Terverifikasi:**
   - **Belajar mandiri:** buka `/katalog` atau `/student/tryouts`.
   - **Mendaftarkan Sekolah / Lembaga sendiri:** buka `/daftar-organisasi` (tombol tersedia di `/organizations`), isi formulir pengajuan, lalu tunggu persetujuan Super Admin di tab **Antrean Pengajuan** (`/organizations`). Setelah disetujui, pemohon otomatis menjadi **Admin Organisasi** sekolah barunya.
   - **Menerima tautan undangan Guru/Siswa:** buka tautan `/gabung-undangan?token=...` yang dibagikan Admin Organisasi.

---

## 4. Ringkasan Checklist Uji Cepat di Staging

- [ ] Buka `/katalog` tanpa login → pastikan grid kartu, filter pill (*Semua / Paket Tryout / Latihan Mandiri*), pencarian, dan tombol **Daftar/Masuk** tampil rapi.
- [ ] Buka `/register` → uji pendaftaran akun umum baru dan alur verifikasi/login.
- [ ] Masuk lewat `/login` sebagai **Admin / Super Admin** dan periksa:
  - `/organizations` — tab Moderasi Pengajuan, Semua Organisasi (+ modal **Atur Kuota AI**), Moderasi Konten Publik, Kode Gabung, indikator **Kuota AI Harian**, Undangan, dan Anggota (+ modal **Reset Sandi**).
  - `/classes` — buat kelas, tambah siswa/guru pengampu, tugaskan tryout ke kelas, dan cek rekap nilai kelas.
  - `/admin/settings?tab=database` — pastikan skema berada di versi **`v15`** dan informasi koneksi database menunjukkan database staging.
  - `/admin/settings?tab=profile` — cek kartu **Privasi & Keamanan Akun** (toggle samarkan nama di leaderboard & hapus akun mandiri).
- [ ] Buka halaman publik `/bantuan`, `/syarat`, dan `/privasi` → pastikan keterbacaan teks dan navigasi footer rapi.
