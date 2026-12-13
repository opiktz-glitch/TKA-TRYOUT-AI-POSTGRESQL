# Alur Pengguna Umum Mendaftar & Menggunakan Tryout TKA lewat Pojok Berkah

Dokumen ini menjelaskan alur lengkap bagi **pengguna umum** yang datang dari situs informasi **Pojok Berkah** (`https://pojokberkah.online/tryout/`) untuk mendaftar, memverifikasi email, dan menggunakan aplikasi **Tryout TKA** (`https://tryout.pojokberkah.online/`).

> **Status Implementasi:** Alur lengkap di bawah ini mengacu pada rancangan di [INTEGRASI_POJOKBERKAH.md](../plans/INTEGRASI_POJOKBERKAH.md) dan [RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md](../plans/RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md). Pada kondisi repo saat ini, **Tahap 1** (tautan *Tentang aplikasi* & *Bantuan* di `/login` serta sanitasi `?next=`) sudah tersedia; sedangkan rute `/register`, `/verifikasi-email`, `/lupa-password`, `/reset-password`, `/daftar-organisasi`, dan endpoint backend-nya akan aktif setelah fase Multi-Tenant diimplementasikan.

---

## Ringkasan Alur (Diagram)

```mermaid
flowchart TD
    A["Buka pojokberkah.online/tryout/"] --> B{"Sudah punya akun?"}
    B -- Belum --> C["Klik Daftar Gratis -> tryout.pojokberkah.online/register"]
    B -- Sudah --> D["Klik Masuk -> tryout.pojokberkah.online/login"]
    C --> E["Isi Nama, Email, Password, Turnstile & centang Syarat/Privasi"]
    E --> F["Akun dibuat sebagai Siswa Umum (email_verified_at = NULL)"]
    F --> G["Email verifikasi dikirim (berlaku 24 jam)"]
    G --> H{"Sudah klik tautan verifikasi?"}
    H -- Belum --> I["Bisa login & lihat katalog, tetapi belum bisa mulai tryout/latihan"]
    H -- Sudah --> J["Klik /verifikasi-email?token=... -> Akun terverifikasi"]
    J --> K["Mulai Tryout & Latihan paket PUBLIC, lihat pembahasan & grafik progres"]
    K --> L["Opsional: Gabung sekolah via kode gabung atau ajukan /daftar-organisasi"]
```

---

## 1. Dari Situs Informasi Pojok Berkah (`pojokberkah.online/tryout/`)

1. Pengguna membuka `https://pojokberkah.online/tryout/` untuk membaca informasi aplikasi, panduan penggunaan, syarat layanan, atau kebijakan privasi.
2. Pengguna memilih salah satu aksi:
   - **Daftar Gratis** → diarahkan ke `https://tryout.pojokberkah.online/register`.
   - **Masuk** (jika sudah memiliki akun) → diarahkan ke `https://tryout.pojokberkah.online/login`.
   - **Daftarkan sekolah/komunitas Anda** → diarahkan ke `https://tryout.pojokberkah.online/daftar-organisasi` (jika belum login, otomatis ke `/login?next=/daftar-organisasi`).

---

## 2. Pendaftaran Mandiri (`/register`)

1. Di `https://tryout.pojokberkah.online/register`, pengguna mengisi formulir:
   - **Nama lengkap** (`full_name`)
   - **Email** (`email`)
   - **Password** (`password`)
   - **Kode gabung (`join_code`)** *(opsional — dikosongkan jika mendaftar sebagai peserta umum)*
   - Verifikasi **Turnstile** (anti-bot)
   - Centang persetujuan **Syarat Layanan** (`https://pojokberkah.online/tryout/syarat/`) dan **Kebijakan Privasi** (`https://pojokberkah.online/tryout/privasi/`).
2. Backend (`POST /api/auth/register`) memvalidasi input & Turnstile, lalu membuat:
   - Akun pengguna pada organisasi **Platform (Umum)** dengan peran `SISWA` dan `email_verified_at = NULL`.
   - Profil siswa pada `t_student`.
   - Jika `join_code` diisi, sistem juga mencatat permintaan gabung ke organisasi tersebut sesuai kebijakan (`AUTO` atau `APPROVAL`).
3. Sistem mengirim **email verifikasi** berisi tautan sekali pakai yang berlaku selama **24 jam**.

---

## 3. Verifikasi Email (`/verifikasi-email`)

| Status Akun | Yang Bisa Dilakukan | Yang Dibatasi |
|---|---|---|
| **Belum verifikasi email** (`email_verified_at = NULL`) | Login, melihat dashboard, melihat katalog paket `PUBLIC`, membuka profil, dan mengirim ulang email verifikasi | **Belum bisa memulai atau mengirim jawaban** Tryout/Latihan (`403 EMAIL_NOT_VERIFIED`). Banner peringatan tampil beserta tautan bantuan `#verifikasi-email`. |
| **Sudah verifikasi email** | Seluruh fitur peserta umum aktif penuh | — |

Proses verifikasi:
1. Pengguna membuka email verifikasi dan mengklik tautan ke `https://tryout.pojokberkah.online/verifikasi-email?token=...`.
2. Aplikasi memanggil `POST /api/auth/verify-email` untuk mengaktifkan status verifikasi, lalu mengarahkan pengguna ke dashboard (atau `/login`).

---

## 4. Menggunakan Aplikasi Tryout TKA (Peserta Umum)

Setelah email terverifikasi, peserta umum dapat:
1. **Mengerjakan Paket `PUBLIC`:** Mengakses daftar **Tryout** dan **Latihan Mandiri** berstatus `PUBLIC` yang disediakan oleh Platform.
2. **Melihat Hasil, Pembahasan & Progres:** Memeriksa skor, pembahasan soal, grafik perkembangan skor, penguasaan topik, serta melakukan **Latihan Ulang Soal Salah** dan **Bookmark Soal**.
3. **Gabung ke Sekolah/Komunitas (Opsional):** Dari menu profil / kartu *Organisasi Saya*, pengguna dapat memasukkan **kode gabung** sekolah kapan saja (`POST /api/student/join-organization`):
   - Jika kebijakan organisasi `AUTO`, akun langsung berpindah ke organisasi sekolah tersebut.
   - Jika `APPROVAL`, status menjadi *Menunggu persetujuan* guru/admin sekolah.
4. **Mendaftarkan Sekolah/Komunitas Baru (Opsional):** Melalui `https://tryout.pojokberkah.online/daftar-organisasi` (khusus pengguna umum yang sudah verifikasi email).

---

## 5. Lupa Password & Bantuan

- **Lupa Password:** Pengguna membuka `https://tryout.pojokberkah.online/lupa-password`, memasukkan email + Turnstile, lalu mengklik tautan di email menuju `https://tryout.pojokberkah.online/reset-password?token=...` (token berlaku 30–60 menit, sekali pakai).
- **Halaman Bantuan:** Dari `/login` dan `/register`, tersedia tautan ke `https://pojokberkah.online/tryout/` (*Tentang aplikasi*) dan `https://pojokberkah.online/tryout/bantuan/` (*Bantuan* beserta anchor per fitur seperti `#verifikasi-email` dan `#siswa-organisasi`).
