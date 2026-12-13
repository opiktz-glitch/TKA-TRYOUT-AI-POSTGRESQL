# Integrasi Aplikasi Tryout TKA (`tryout.pojokberkah.online`) dengan Pojok Berkah (`pojokberkah.online/tryout/`)

Dokumen ini berisi daftar pekerjaan yang harus dibuat atau dipastikan di repo aplikasi **Tryout TKA** (`https://tryout.pojokberkah.online/`) agar terhubung dengan situs informasi statis di repo **Pojok Berkah** (`https://pojokberkah.online/tryout/`), sesuai **Revisi 3.2 (K13 & Bagian 8.1)** pada [RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md](RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md).

---

## 1. Prinsip Koneksi Dua Arah

- **Landing statis (`pojokberkah.online/tryout/`)**: hanya berisi informasi, panduan, syarat/privasi, dan tombol CTA ke aplikasi. Tidak memuat form login, tidak menyimpan cookie/token sesi, dan tidak memanggil API autentikasi.
- **Aplikasi inti (`tryout.pojokberkah.online`)**: menangani seluruh login, registrasi, sesi JWT, ujian, dan database. Pengunjung rutin yang langsung membuka aplikasi tidak dilewatkan ke landing.

---

## 2. Rute Frontend yang Wajib Tersedia di `tryout.pojokberkah.online`

Halaman-halaman di `pojokberkah.online/tryout/` sudah menautkan langsung ke URL berikut. Pastikan seluruh rute ini aktif di SPA React aplikasi Tryout:

| Rute di `tryout.pojokberkah.online` | Sumber Tautan dari `pojokberkah.online` | Perilaku yang Diharapkan |
|---|---|---|
| `/` | Bookmark / akses langsung | Jika belum login → arahkan ke `/login`. Jika sudah login → dashboard sesuai peran (`SISWA`/`GURU`/`ADMIN`/Super Admin). |
| `/login` | Header, Hero, Panduan, Syarat, Privasi | Form login (Username atau Email + password), tautan ke `/register` dan `/lupa-password`, serta tautan kecil *"Tentang aplikasi / Bantuan"* ke `https://pojokberkah.online/tryout/bantuan/`. |
| `/register` | Header, Hero ("Daftar gratis"), Kartu Umum, Panduan | Form daftar mandiri (`full_name`, `email`, `password`, `join_code` opsional, Turnstile, dan checkbox persetujuan ke Syarat & Privasi). |
| `/lupa-password` | FAQ Landing Page | Form permintaan reset password via email (+ Turnstile). |
| `/reset-password` | Tautan di email reset password | Memproses `token` reset password dan form password baru. |
| `/daftar-organisasi` | Kartu Sekolah/Komunitas ("Daftarkan sekolah/komunitas Anda") & Panduan | Wajib login sebagai pengguna umum ber-email terverifikasi (bila belum login, arahkan ke `/login?next=/daftar-organisasi`). |
| `/verifikasi-email` | Tautan di email verifikasi | Memproses token verifikasi email lalu mengarahkan pengguna ke dashboard atau `/login`. |

### Keamanan Parameter `next` pada `/login`
- Saat rute terproteksi (mis. `/daftar-organisasi` atau tautan undangan) mengarahkan ke `/login?next=<path>`, validasi bahwa `next` **hanya berupa path internal aplikasi** (diawali `/` tunggal, bukan `//host` atau URL penuh `https://...`, dan `new URL(next, window.location.origin).origin === window.location.origin`) untuk mencegah *open redirect*.

---

## 3. Tautan Balik dari `tryout.pojokberkah.online` ke `pojokberkah.online`

Tambahkan tautan berikut di UI aplikasi Tryout TKA:

| Lokasi di Aplikasi Tryout | Tautan Tujuan di `pojokberkah.online` |
|---|---|
| Halaman `/login` & `/register` ("Tentang aplikasi") | `https://pojokberkah.online/tryout/` |
| Halaman `/login` & `/register` ("Bantuan") | `https://pojokberkah.online/tryout/bantuan/` |
| Checkbox persetujuan di `/register` & `/daftar-organisasi` | `https://pojokberkah.online/tryout/syarat/` dan `https://pojokberkah.online/tryout/privasi/` |

### Tautan Bantuan Kontekstual (Anchor `#id` Sudah Disiapkan)
Halaman `https://pojokberkah.online/tryout/bantuan/` sudah memiliki anchor per bagian agar bisa ditautkan langsung dari komponen UI terkait:

| Kondisi / Komponen di Aplikasi | URL Bantuan Kontekstual |
|---|---|
| Banner *"Email belum terverifikasi"* | `https://pojokberkah.online/tryout/bantuan/#verifikasi-email` |
| Kartu *Organisasi Saya* / status *"Menunggu persetujuan"* | `https://pojokberkah.online/tryout/bantuan/#siswa-organisasi` |
| Portal Pengguna Umum / Katalog | `https://pojokberkah.online/tryout/bantuan/#pengguna-umum` |
| Portal Guru (persetujuan, bank soal, kelas) | `https://pojokberkah.online/tryout/bantuan/#guru` |
| Portal Admin Organisasi (impor CSV, undangan guru) | `https://pojokberkah.online/tryout/bantuan/#admin-organisasi` |
| Form `/daftar-organisasi` & *Status Pengajuan* | `https://pojokberkah.online/tryout/bantuan/#daftar-organisasi` |
| Bantuan umum / kendala login | `https://pojokberkah.online/tryout/bantuan/#faq` |

---

## 4. Pekerjaan Backend & Email di Aplikasi Tryout

1. **Endpoint Auth & Organisasi yang dibutuhkan alur di atas:**
   - `POST /api/auth/register` (mendukung `join_code` opsional + verifikasi Turnstile + buat profil `t_student`)
   - `POST /api/auth/verify-email` & `POST /api/auth/resend-verification`
   - `POST /api/auth/forgot-password` & `POST /api/auth/reset-password`
   - `POST /api/org-applications`, `GET /api/org-applications/mine`, `PATCH /api/org-applications/{id}`, `POST /api/org-applications/{id}/cancel`
2. **Email Verifikasi & Reset Password (Gmail SMTP):**
   - Tautan di isi email harus mengarah ke `https://tryout.pojokberkah.online/verifikasi-email?token=...` dan `https://tryout.pojokberkah.online/reset-password?token=...`.
   - Gunakan alamat pengirim/kontak yang konsisten dengan halaman publik (`admin@pojokberkah.online` atau alias yang aktif).
3. **Opsional — Cuplikan Paket `PUBLIC` Dinamis:**
   - Saat ini bagian *"Cuplikan paket latihan umum"* di `pojokberkah.online/tryout/` masih bersifat statis.
   - Jika nanti ingin mengambil daftar paket secara langsung, sediakan endpoint *read-only* tanpa autentikasi `GET /api/catalog` di `tryout.pojokberkah.online` dan aktifkan header CORS hanya untuk origin `https://pojokberkah.online` (dengan *fallback* statis bila API sedang tidak terjangkau).

---

## 5. Tahapan Implementasi Integrasi

1. **Tahap 1 — Tautan Publik & Sanitasi `?next=` di `/login`** *(ringan, bisa dikerjakan lebih dulu)*
   - Tambahkan tautan *"Tentang aplikasi"* (`https://pojokberkah.online/tryout/`) dan *"Bantuan"* (`https://pojokberkah.online/tryout/bantuan/`) di halaman `/login`.
   - Tambahkan helper validasi `?next=` (internal path saja, tolak `//` dan URL eksternal) di alur login & `ProtectedRoute`.
2. **Tahap 2 — Fondasi Skema & Auth Publik (dari `RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md`)**
   - Migrasi `t_user` (`email`, `email_verified_at`, `organization_id`, `role`), `t_organization`, `t_email_token`, Turnstile, dan Gmail SMTP.
   - Implementasikan `POST /api/auth/register`, `verify-email`, `resend-verification`, `forgot-password`, `reset-password`.
3. **Tahap 3 — Halaman Auth Publik Frontend**
   - Buat rute & halaman `/register`, `/lupa-password`, `/reset-password`, dan `/verifikasi-email` beserta tautan ke Syarat & Privasi (`pojokberkah.online/tryout/syarat/` & `/privasi/`).
4. **Tahap 4 — Pengajuan Organisasi & Bantuan Kontekstual**
   - Implementasikan `t_org_application`, endpoint `/api/org-applications*`, dan halaman `/daftar-organisasi` (termasuk redirect `/login?next=/daftar-organisasi`).
   - Pasang seluruh tautan bantuan kontekstual `#id` di banner verifikasi email, kartu organisasi, dan portal Guru/Admin.
5. **Tahap 5 — Katalog Publik Opsional (`GET /api/catalog`)**
   - Sediakan endpoint `GET /api/catalog` *read-only* tanpa login + izinkan CORS hanya untuk `https://pojokberkah.online`.

---

## 6. Checklist Verifikasi Koneksi Sebelum Go-Live

- [ ] Klik tombol **Daftar** dari `pojokberkah.online/tryout/` membuka `https://tryout.pojokberkah.online/register` tanpa error 404.
- [ ] Klik tombol **Masuk** membuka `https://tryout.pojokberkah.online/login`.
- [ ] Klik **Daftarkan sekolah/komunitas Anda** membuka `https://tryout.pojokberkah.online/daftar-organisasi` (atau redirect ke `/login?next=/daftar-organisasi`, lalu kembali ke `/daftar-organisasi` setelah login).
- [ ] Uji `?next=https://evil.com` dan `?next=//evil.com` pada `/login` ditolak/diabaikan (tetap ke dashboard).
- [ ] Tautan **Syarat Layanan** dan **Kebijakan Privasi** di `/register` serta `/daftar-organisasi` membuka `https://pojokberkah.online/tryout/syarat/` dan `https://pojokberkah.online/tryout/privasi/`.
- [ ] Tautan bantuan kontekstual dari banner verifikasi email & kartu organisasi membuka anchor `#verifikasi-email` dan `#siswa-organisasi` dengan tepat.
- [ ] Email verifikasi mengarah ke `https://tryout.pojokberkah.online/verifikasi-email?...` dan setelah verifikasi pengguna bisa memulai paket `PUBLIC`.
