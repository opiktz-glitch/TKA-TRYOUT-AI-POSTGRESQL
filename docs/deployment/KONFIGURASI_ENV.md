# Panduan Konfigurasi Environment Variable (`.env`) — Backend & Frontend

Dokumen ini merangkum seluruh variabel lingkungan (`.env`) yang digunakan oleh **Backend (FastAPI)** dan **Frontend (React + Vite)** pada **TKA TryOut AI (`v05.0`)**, lengkap dengan contoh nilai untuk pengembangan lokal, server Docker `kantor` (staging), dan produksi (`Vercel + Neon`).

> **Peringatan Keamanan:**
> - **Jangan pernah** menaruh file `.env` asli atau kredensial sungguhan ke dalam Git.
> - Gunakan [backend/.env.example](../../backend/.env.example) dan [frontend/.env.example](../../frontend/.env.example) sebagai template.
> - **Jangan pernah** memberi awalan `VITE_` pada kunci rahasia (`SECRET_KEY`, `TURNSTILE_SECRET_KEY`, `SMTP_PASSWORD`, `DATABASE_URL`) karena seluruh variabel `VITE_*` ditanam ke bundle JavaScript browser.

---

## 1. Backend (`backend/.env`)

### A. Database, Mode Demo, & Backup PostgreSQL

| Variabel | Wajib? | Contoh Nilai | Keterangan |
|---|---|---|---|
| `DATABASE_URL` | **Wajib** | `postgresql://user:pass@host:5432/dbname?sslmode=require` | Koneksi PostgreSQL utama (SQLite tidak didukung). Di produksi gunakan role non-superuser (`NOSUPERUSER NOBYPASSRLS`) agar RLS v15 aktif penuh. |
| `DEMO_DATABASE_URL` | Opsional | `postgresql://demo_ro:pass@host:5432/db_demo` | Koneksi PostgreSQL read-only terpisah khusus akun `DEMO_VIEWER`. |
| `DEMO_SECRET_KEY` | Wajib jika `DEMO_DATABASE_URL` diisi | *(string acak ≥ 32 karakter)* | Kunci penandatangan JWT khusus sesi demo; **harus berbeda** dari `SECRET_KEY`. |
| `POSTGRES_BACKUP_ENABLED` | Opsional | `true` *(Docker kantor)* / `false` *(Vercel)* | Mengaktifkan fitur backup/restore PostgreSQL di Pengaturan Admin. Default nonaktif. |
| `POSTGRES_BACKUP_DIR` | Opsional | `/app/backups` | Direktori dasar penyimpanan file `.dump` backup. |
| `POSTGRES_BACKUP_RETENTION` | Opsional | `14` | Jumlah maksimum file backup yang disimpan sebelum yang terlama dibersihkan. |
| `POSTGRES_PG_DUMP_PATH` | Opsional | `/usr/lib/postgresql/18/bin/pg_dump` | Path executable `pg_dump` bila tidak berada di `PATH` sistem. |
| `POSTGRES_PG_RESTORE_PATH` | Opsional | `/usr/lib/postgresql/18/bin/pg_restore` | Path executable `pg_restore` bila tidak berada di `PATH` sistem. |
| `NEON_SOURCE_DATABASE_URL` | Opsional *(staging kantor)* | `postgresql://...@ep-xxx.neon.tech/neondb?sslmode=require` | Sumber Neon untuk sinkronisasi satu arah ke `app_staging` melalui `backend/scripts/sync_from_neon.py`. |

### B. Autentikasi, JWT, CORS, & Mode Aplikasi

| Variabel | Wajib? | Contoh Nilai | Keterangan |
|---|---|---|---|
| `SECRET_KEY` | **Wajib** | *(hasil `python -c "import secrets; print(secrets.token_urlsafe(64))"`) * | Kunci rahasia JWT & turunan kunci enkripsi Fernet API Key AI. Saat pertama kali jalan, otomatis disalin ke `t_app_setting`. |
| `ALGORITHM` | Opsional | `HS256` | Algoritma penandatangan JWT (default `HS256`). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Opsional | `60` | Masa berlaku access token JWT dalam menit (default `60`). |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Opsional | `14` | Masa berlaku refresh token dalam hari (default `14`). |
| `APP_MODE` | Opsional | `production` *(produksi/Docker)* / `development` *(lokal)* | Saat `production`, Swagger (`/docs`, `/redoc`, `/openapi.json`) dan regex CORS LAN dinonaktifkan otomatis. |
| `CORS_ORIGINS` | **Wajib di produksi** | `https://tryout.pojokberkah.online,https://pojokberkah.online` | Daftar origin frontend yang diizinkan, dipisah koma tanpa spasi dan tanpa trailing slash. |
| `TRUSTED_PROXIES` | Opsional | `127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16` | IP/CIDR reverse proxy tepercaya (Nginx/Cloudflare/Docker) agar header `CF-Connecting-IP`/`X-Real-IP`/`X-Forwarded-For` tidak bisa dipalsukan. |

### C. Multi-Tenant, Email (Gmail SMTP), & Turnstile (`v05.0`)

| Variabel | Wajib? | Contoh Nilai | Keterangan |
|---|---|---|---|
| `APP_BASE_URL` | **Wajib di produksi/staging** | `https://tryout.pojokberkah.online` *(produksi)* / `https://tryouttes.rumahzafira.online` *(staging)* | Basis URL frontend untuk tautan verifikasi email, reset kata sandi, dan undangan organisasi. Default `http://localhost:5173`. |
| `SMTP_HOST` | Opsional | `smtp.gmail.com` | Host server SMTP (default `smtp.gmail.com`). |
| `SMTP_PORT` | Opsional | `587` | Port STARTTLS SMTP (default `587`). |
| `SMTP_USER` | **Wajib untuk kirim email** | `emailanda@gmail.com` | Alamat akun pengirim SMTP Gmail. Bila kosong di dev/staging, registrasi tetap jalan dan email dicatat di `t_email_outbox`. |
| `SMTP_PASSWORD` | **Wajib untuk kirim email** | `xxxx xxxx xxxx xxxx` | **App Password 16 digit** Gmail (wajib 2FA aktif di akun Google, bukan password login biasa). |
| `MAIL_FROM` | Disarankan | `TKA Tryout <emailanda@gmail.com>` | Nama & alamat pengirim yang tampil di kotak masuk penerima (fallback ke `SMTP_USER`). |
| `SMTP_TIMEOUT_SECONDS` | Opsional | `5` | Batas waktu koneksi SMTP dalam detik (default `5`). |
| `SMTP_DAILY_LIMIT` | Opsional | `450` | Batas harian pengiriman email agar aman di bawah kuota Gmail (~500/hari). |
| `TURNSTILE_SITE_KEY` | Opsional | `0x4AAAAAAA...` *(kosongkan jika tidak dipakai)* | *Site Key* Cloudflare Turnstile (harus cocok dengan `VITE_TURNSTILE_SITE_KEY`). Aman dikosongkan bila tidak memakai Turnstile. |
| `TURNSTILE_SECRET_KEY` | Opsional | `0x4AAAAAAA...` *(kosongkan jika tidak dipakai)* | *Secret Key* Cloudflare Turnstile untuk verifikasi server-side. Bila kosong, verifikasi Turnstile dilewati dan endpoint tetap dilindungi rate-limit + verifikasi email. |

### D. Bootstrap Admin, Provider AI (Fallback Awal), & Port

| Variabel | Wajib? | Contoh Nilai | Keterangan |
|---|---|---|---|
| `DEFAULT_ADMIN_USERNAME` | Opsional | `admin` | Dipakai **hanya sekali** saat tabel `t_user` masih benar-benar kosong. |
| `DEFAULT_ADMIN_PASSWORD` | Opsional | *(sandi kuat)* | Password awal akun bootstrap admin (segera ganti setelah login pertama). |
| `AI_PROVIDER` | Opsional | `GEMINI` atau `OLLAMA` | Fallback awal provider AI sebelum admin mengaturnya lewat UI **Pengaturan → Model AI**. |
| `OLLAMA_BASE_URL` | Opsional | `http://localhost:11434` | URL server Ollama lokal (bila memakai Ollama). |
| `OLLAMA_MODEL` | Opsional | `llama3.2:3b` | Model teks default Ollama. |
| `OLLAMA_VISION_MODEL` | Opsional | `llava` | Model vision default Ollama untuk impor gambar. |
| `GEMINI_API_KEY` | Opsional | `AIza...` | Fallback awal API Key Gemini (setelah diatur di UI, disimpan terenkripsi di `t_app_setting`). |
| `GEMINI_MODEL` | Opsional | `gemini-3.5-flash-lite` | Model utama Gemini. |
| `GEMINI_FALLBACK_MODEL` | Opsional | *(kosong atau nama model)* | Model cadangan otomatis bila model utama terkena error sementara (`503`/`500`). |
| `GEMINI_BASE_URL` | Opsional | `https://generativelanguage.googleapis.com/v1beta` | Endpoint dasar Gemini API. |
| `FRONTEND_PORT` / `BACKEND_PORT` | Opsional | `5173` / `8000` | Hanya untuk contoh tampilan URL pada tab **Pengaturan → Jaringan**. |

### Contoh Lengkap `backend/.env` (Produksi Vercel / Server)

```env
DATABASE_URL=postgresql://app_user:STRONG_PASSWORD@ep-xxxx-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
SECRET_KEY=ganti_dengan_token_acak_64_karakter
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=14
APP_MODE=production

CORS_ORIGINS=https://tryout.pojokberkah.online,https://pojokberkah.online
APP_BASE_URL=https://tryout.pojokberkah.online
TRUSTED_PROXIES=127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=admin@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx
MAIL_FROM=TKA Tryout <admin@gmail.com>
SMTP_TIMEOUT_SECONDS=5
SMTP_DAILY_LIMIT=450

TURNSTILE_SITE_KEY=0x4AAAAAAA_SITE_KEY
TURNSTILE_SECRET_KEY=0x4AAAAAAA_SECRET_KEY
```

---

## 2. Frontend (`frontend/.env` atau Environment Variables Vercel)

| Variabel | Wajib? | Contoh Lokal | Contoh Docker Kantor | Contoh Produksi (Vercel) | Keterangan |
|---|---|---|---|---|---|
| `VITE_API_URL` | **Wajib** | `http://localhost:8000` | `/` *(lewat proxy Nginx `/api/`)* | `/` *(atau URL API backend)* | Basis URL panggilan API dari browser. |
| `VITE_TURNSTILE_SITE_KEY` | Opsional | *(kosong)* | *(kosong)* | *(kosong jika tidak dipakai)* | *Site Key* Cloudflare Turnstile untuk menampilkan widget anti-bot di `/register`, `/lupa-password`, dan `/daftar-organisasi`. Bila kosong, widget otomatis disembunyikan. |

### Contoh `frontend/.env` (Pengembangan Lokal)

```env
VITE_API_URL=http://localhost:8000
VITE_TURNSTILE_SITE_KEY=
```

> **Catatan Build Vite / Vercel:** Variabel `VITE_*` dibaca **pada saat build** (`npm run build`), bukan saat runtime. Setiap kali mengubah `VITE_API_URL` atau `VITE_TURNSTILE_SITE_KEY` di Vercel, wajib lakukan **Redeploy** agar nilai baru masuk ke bundle frontend.

---

## 3. Catatan Khusus Pengujian Backend (`backend/.env.test`)

Untuk menjalankan suite tes otomatis (`backend/scripts/run_tests.ps1`), salin `backend/.env.test.example` menjadi `backend/.env.test` dan arahkan `DATABASE_URL` **hanya** ke database PostgreSQL khusus tes yang terisolasi (mis. `app_test`). Runner tes akan otomatis menolak berjalan bila `backend/.env.test` belum ada atau mengarah ke database yang sama dengan `backend/.env`.
