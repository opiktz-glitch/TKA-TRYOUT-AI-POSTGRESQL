# Rencana Penerapan Mode Umum & Komunitas/Sekolah (Hybrid Multi-Tenant) — Revisi 3.3

> Revisi 3 memasukkan keputusan produk: **satu akun = satu organisasi** (tanpa multi-membership), gabung organisasi **dengan persetujuan**, pengguna umum **wajib verifikasi email**, **guru boleh mengajukan konten ke PUBLIC**, **semuanya gratis** (tanpa plan/langganan), **tanpa kebijakan usia/persetujuan orang tua**, dan email dikirim lewat **Gmail**.
> Dibanding Revisi 2: `t_membership` dan pemilih konteks dihapus (lebih sederhana), diganti `t_user.organization_id` + tabel permintaan gabung `t_join_request`.
> Revisi 3.1 menambah **mekanisme pendaftaran organisasi, guru, dan admin** (bagian 6.7): pengajuan organisasi lewat form di aplikasi (`t_org_application`) yang ditinjau Super Admin, guru tidak boleh mendaftar sendiri, admin tambahan hanya ditunjuk, serta **guru dan admin wajib email terverifikasi**.
> Revisi 3.2 menambah **Landing Page, Panduan Penggunaan, dan Alur Masuk** (bagian 8.1): landing statis terpisah untuk pengunjung baru, login tetap langsung di aplikasi (tidak wajib lewat landing).
> Revisi 3.3 menyelaraskan rencana dengan kondisi aplikasi terbaru (skema **v8**): `t_audit_log` yang **sudah ada** diperluas (bukan dibuat ulang), migrasi Multi-Tenant dimulai dari **v9**, relasi jadwal/PIN tryout (v6) dengan penugasan kelas, cakupan isolasi untuk fitur Monitor Real-Time, Bookmark/Latihan Soal Salah, Analisis Butir, dan Log Aktivitas, **Tahap 0** (database tes terisolasi), domain seragam `tryout.pojokberkah.online`, serta target deployment Docker `kantor`.
>
> Dokumen terkait: [INTEGRASI_POJOKBERKAH.md](INTEGRASI_POJOKBERKAH.md), [ALUR_PENGGUNA_UMUM_POJOKBERKAH.md](../guides/ALUR_PENGGUNA_UMUM_POJOKBERKAH.md), dan [ALUR_PENGGUNA_ORGANISASI_POJOKBERKAH.md](../guides/ALUR_PENGGUNA_ORGANISASI_POJOKBERKAH.md).

---

## 1. Tujuan

Mengembangkan **TKA Tryout** dari model satu sekolah menjadi **Hybrid Multi-Tenant** dalam satu codebase dan satu database PostgreSQL:

1. **Pengguna Umum (perseorangan)**: daftar mandiri, mengerjakan paket `PUBLIC` (soal dari admin/hasil kurasi), memantau riwayat dan analisis nilai pribadi.
2. **Organisasi (sekolah, les/bimbel, komunitas)**: ruang terisolasi berisi guru, siswa, kelas, bank soal privat, paket internal, rekap nilai, leaderboard internal, dan laporan analisis butir soal. Organisasi **boleh membagikan** paketnya ke organisasi lain atau mengajukannya ke katalog umum.
3. **Satu akun, satu organisasi**: pengguna umum yang bergabung ke sebuah organisasi berpindah dari "Mode Umum" ke organisasi tersebut; bila keluar, kembali ke Mode Umum. Riwayat nilai tetap tersimpan.

Syarat tetap: kompatibel dengan data produksi, migrasi berversi (`backend/db_migrations.py`), dan mode demo read-only (`DEMO_VIEWER`).

---

## 2. Kondisi Saat Ini & Celah

- Tidak ada entitas organisasi; kolom `school` pada `t_student` hanya teks bebas.
- Semua `Tryout` aktif dan `Practice` `PUBLISHED` tampil ke seluruh siswa.
- Tidak ada registrasi mandiri; semua akun dibuat Admin/Guru.
- Semua `ADMIN` memiliki akses penuh ke pengguna, pengaturan AI, `SECRET_KEY`, skema DB, dan backup.
- Akun belum punya email, sehingga belum ada verifikasi maupun reset password mandiri.

**Fitur yang sudah ada saat Revisi 3.3 (skema v8) dan wajib ikut diisolasi per organisasi:**

- Monitor Ujian Real-Time (`GET /api/tryouts/{id}/live-monitor`), jadwal buka–tutup dan PIN tryout (`t_tryout.start_at`, `end_at`, `access_code`, migrasi v6).
- Bookmark soal (`t_student_bookmark`, v7) dan Latihan Ulang Soal Salah/Bookmark (`/api/student/review-practice/*`).
- Analisis Butir Soal (`/api/tryouts/{id}/item-analysis`) dan akses dari halaman Laporan Guru/Admin.
- Audit Log aktivitas (`t_audit_log`, v8; `GET /api/admin/audit-logs`).
- Konfigurasi AI tunggal OpenAI-compatible (`/api/settings/ai-config`), global untuk seluruh aplikasi.
- Backup/restore PostgreSQL dengan validasi tabel inti (`t_app_setting`) dan versi skema, serta `backup-scheduler` pada Docker `kantor`.
- Tautan *Tentang aplikasi/Bantuan* ke `pojokberkah.online/tryout/` dan sanitasi `?next=` pada `/login` (Tahap 1 integrasi, lihat [INTEGRASI_POJOKBERKAH.md](INTEGRASI_POJOKBERKAH.md)).

---

## 3. Keputusan yang Sudah Ditetapkan

| # | Keputusan | Dampak pada desain |
|---|---|---|
| K1 | Satu orang hanya satu organisasi | `t_user.organization_id` tunggal; tidak ada pemilih konteks; JWT membawa `org_id` tetap |
| K2 | `join_policy` default **APPROVAL** | Permintaan gabung masuk antrean `t_join_request` sampai disetujui |
| K3 | Pengguna umum **wajib verifikasi email** sebelum mengerjakan paket | Guard `require_verified_email` pada endpoint start/submit attempt |
| K4 | **Guru boleh** mengajukan konten ke `PUBLIC` | Pengajuan guru → moderasi Super Admin (tetap ada antrean review) |
| K5 | Semua gratis | Tidak ada `t_plan`/langganan; kuota AI cukup lewat `ai_daily_limit` per organisasi |
| K6 | Tanpa kebijakan usia/persetujuan orang tua | Tidak ada `birth_year`/`guardian_consent_at`; cukup halaman Syarat & Privasi ringan |
| K7 | Email lewat **Gmail** | `email_service.py` dengan SMTP Gmail + App Password; lihat bagian 6.6 |
| K8 | Sekolah/komunitas **mengajukan** pendaftaran lewat form di aplikasi, aktif setelah ditinjau Super Admin | Tabel `t_org_application`, antrean moderasi di portal Super Admin (bagian 6.7) |
| K9 | **Guru tidak boleh mendaftar sendiri** | Guru dibuat admin, diundang lewat tautan khusus terikat email, atau diangkat dari anggota |
| K10 | Admin tambahan hanya ditunjuk Admin Organisasi/Super Admin; Super Admin hanya lewat server | Perubahan peran tercatat di audit log; admin terakhir tidak bisa dihapus |
| K11 | **Guru, Admin Organisasi, dan Super Admin wajib email terverifikasi**; siswa buatan organisasi boleh tanpa email | Validasi di pembuatan akun, impor, dan pengangkatan peran |
| K12 | **Landing page statis terpisah** dari aplikasi + halaman panduan; **login langsung di aplikasi**, landing hanya pintu masuk opsional | Pengguna rutin tidak melewati landing; landing tetap hidup saat backend sedang restart/pemeliharaan |
| K13 | Landing page dan panduan TKA dipasang di **`pojokberkah.online`** | Karena domain itu juga menjadi hub usaha lain, halaman TKA berada di jalur sendiri (`/tryout`, panduan `/tryout/bantuan`, Syarat/Privasi `/tryout/syarat` dan `/tryout/privasi`), bukan di halaman utama hub |

Keputusan arsitektur (tetap dari revisi sebelumnya):

| # | Keputusan | Alasan |
|---|---|---|
| D1 | Organisasi sistem **"Platform"** menaungi pengguna umum & konten `PUBLIC` | Tidak ada `organization_id IS NULL` bermakna ganda |
| D2 | Peran memakai `t_user.role` yang sudah ada (`ADMIN`/`GURU`/`SISWA`) + flag `is_super_admin` | Kompatibel dengan kode lama; tanpa enum peran baru |
| D3 | Visibilitas 3 tingkat: `PRIVATE`, `SHARED`, `PUBLIC` | Mendukung berbagi tanpa membuka semuanya |
| D4 | Berbagi konten dengan **clone**, bukan referensi hidup | Perubahan sumber tidak merusak paket yang sedang dikerjakan |
| D5 | Isolasi berlapis: filter aplikasi (`tenant_scope.py`) + **RLS PostgreSQL** | Jaring pengaman bila ada router lupa memfilter |

---

## 4. Rancangan Model Data & Migrasi

Semua perubahan didaftarkan sebagai migrasi berversi yang idempoten di `backend/db_migrations.py` (`IF NOT EXISTS`, backfill dalam transaksi).

> **Penomoran migrasi:** skema aplikasi saat ini berada di **v8** (v6 jadwal/PIN tryout, v7 `t_student_bookmark`, v8 `t_audit_log`). Migrasi Multi-Tenant dimulai dari **v9**, satu versi per tahap pada Bagian 12 (mis. v9 fondasi organisasi, v10 undangan/permintaan gabung, dst.). Nama tabel dan kolom wajib diverifikasi langsung dari `backend/models.py` sebelum menulis DDL. Backup/restore menolak berkas dump yang versi skemanya lebih baru dari aplikasi, sehingga catat versi setiap rilis.

### 4.1 `t_organization`

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | `SERIAL PK` | |
| `name` | `VARCHAR(150) NOT NULL` | Nama sekolah/les/komunitas |
| `slug` | `VARCHAR(100) UNIQUE NOT NULL` | Pengenal URL |
| `org_type` | `VARCHAR(30) NOT NULL DEFAULT 'SCHOOL'` | `SCHOOL` \| `COURSE` \| `COMMUNITY` \| `PLATFORM` |
| `join_policy` | `VARCHAR(20) NOT NULL DEFAULT 'APPROVAL'` | `APPROVAL` (default) \| `AUTO` \| `CLOSED` |
| `join_code` | `VARCHAR(24) UNIQUE NULL` | Kode gabung (dapat dirotasi) |
| `allow_public_content` | `BOOLEAN NOT NULL DEFAULT TRUE` | Anggota boleh melihat paket `PUBLIC` |
| `allow_content_sharing` | `BOOLEAN NOT NULL DEFAULT FALSE` | Guru/admin boleh berbagi ke luar & mengajukan ke publik |
| `ai_daily_limit` | `INTEGER NOT NULL DEFAULT 50` | Kuota generate soal AI per hari |
| `is_active` | `BOOLEAN NOT NULL DEFAULT TRUE` | Nonaktifkan tanpa menghapus data |
| `created_at` | `TIMESTAMP NOT NULL` | UTC |

Data awal: organisasi `Platform` (`slug='platform'`, `org_type='PLATFORM'`) yang tidak boleh dihapus/dinonaktifkan.

### 4.2 Perubahan `t_user` (serta sinkronisasi `t_student` & `t_teacher`)

- `organization_id INTEGER NOT NULL REFERENCES t_organization(id)` + index `idx_user_org_role (organization_id, role)`.
  - Pengguna umum: `organization_id = Platform`, `role = SISWA`.
  - Super Admin: `is_super_admin = TRUE`, `organization_id = Platform`.
  - Admin Organisasi: `role = ADMIN`, `is_super_admin = FALSE`, `organization_id = organisasinya`.
- `is_super_admin BOOLEAN NOT NULL DEFAULT FALSE`.
- `token_version INTEGER NOT NULL DEFAULT 1` (dinaikkan saat peran/organisasi/status berubah untuk langsung menolak token akses lama).
- `email VARCHAR(255) NULL` + unique index pada `lower(email)` (`WHERE email IS NOT NULL`); `email_verified_at TIMESTAMP NULL`.
- `must_change_password BOOLEAN NOT NULL DEFAULT FALSE` (akun yang dibuat guru/admin).
- `status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'` (`ACTIVE` \| `SUSPENDED`), `deleted_at TIMESTAMP NULL`, `last_login_at TIMESTAMP NULL`.
- Username tetap ada (siswa tanpa email); login menerima **username atau email**.
- Aturan email: `role` `GURU`/`ADMIN` dan `is_super_admin` **wajib** punya `email` terverifikasi (divalidasi di aplikasi saat membuat akun, impor, atau mengangkat peran; kolom tetap `NULL`-able demi siswa tanpa email).
- **Sinkronisasi profil `t_student` & `t_teacher`**: saat registrasi mandiri (`/register`) harus otomatis membuat baris `t_student`, dan saat `SISWA` diangkat menjadi `GURU` (bagian 6.7.B) wajib membuat baris `t_teacher` jika belum ada agar endpoint di `student.py` dan `teacher.py` tetap kompatibel.

### 4.3 Permintaan Gabung: `t_join_request` (baru)

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | `SERIAL PK` | |
| `user_id` | `INTEGER NOT NULL REFERENCES t_user(id)` | Pemohon |
| `organization_id` | `INTEGER NOT NULL REFERENCES t_organization(id)` | Tujuan |
| `status` | `VARCHAR(20) NOT NULL DEFAULT 'PENDING'` | `PENDING` \| `APPROVED` \| `REJECTED` \| `CANCELLED` |
| `via` | `VARCHAR(20) NOT NULL` | `CODE` \| `INVITE_LINK` |
| `decided_by` / `decided_at` | | Admin/guru yang memutuskan |
| `created_at` | `TIMESTAMP NOT NULL` | |

Constraint: hanya satu `PENDING` per `user_id` (partial unique index). Saat `APPROVED`: `t_user.organization_id` diubah ke organisasi tujuan dalam satu transaksi. Jalur `AUTO` dan tautan undangan langsung membuat `APPROVED`.

### 4.3b Pengajuan Organisasi: `t_org_application` (baru)

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | `SERIAL PK` | |
| `applicant_user_id` | `INTEGER NOT NULL REFERENCES t_user(id)` | Pemohon (calon admin pertama), email harus terverifikasi |
| `org_name` | `VARCHAR(150) NOT NULL` | Nama sekolah/les/komunitas |
| `org_type` | `VARCHAR(30) NOT NULL` | `SCHOOL` \| `COURSE` \| `COMMUNITY` |
| `city` | `VARCHAR(100) NULL` | |
| `contact_phone` | `VARCHAR(30) NULL` | Nomor WhatsApp untuk verifikasi lanjutan |
| `description` | `TEXT NULL` | Tujuan pemakaian, perkiraan jumlah guru/siswa |
| `status` | `VARCHAR(20) NOT NULL DEFAULT 'PENDING'` | `PENDING` \| `APPROVED` \| `REJECTED` \| `CANCELLED` |
| `review_note` | `TEXT NULL` | Alasan (wajib saat menolak) |
| `reviewed_by` / `reviewed_at` | | Super Admin peninjau |
| `created_organization_id` | `INTEGER NULL REFERENCES t_organization(id)` | Terisi saat disetujui |
| `created_at` | `TIMESTAMP NOT NULL` | |

Constraint: satu `PENDING` per pemohon (partial unique index); jeda 7 hari setelah penolakan sebelum mengajukan lagi.

### 4.4 Kelas & Mata Pelajaran

- `t_class(id, organization_id, name, academic_year, is_active)`.
- `t_class_member(class_id, user_id, UNIQUE(class_id, user_id))`.
- `t_class_teacher(class_id, user_id)`.
- **`t_subject` (Mata Pelajaran)**: tetap bersifat **katalog global** (dikelola Super Admin) pada fase awal agar katalog `PUBLIC`, fitur *clone* paket, dan katalog kurikulum (`backend/curriculum_catalog.py`) tetap seragam antar organisasi.

### 4.5 Konten: `t_question`, `t_tryout`, `t_practice`

- `organization_id INTEGER NOT NULL REFERENCES t_organization(id)` + index (konten publik memakai organisasi Platform).
- `visibility VARCHAR(20) NOT NULL DEFAULT 'PRIVATE'` + index: `PRIVATE` \| `SHARED` \| `PUBLIC`.
- `publish_status VARCHAR(20) NOT NULL DEFAULT 'NONE'`: `NONE` \| `PENDING` \| `APPROVED` \| `REJECTED`; `publish_note TEXT NULL` (alasan tolak/catatan).
- `submitted_by INTEGER NULL` (guru pengaju), `source_content_id INTEGER NULL`, `source_org_id INTEGER NULL` (jejak clone), `created_by INTEGER NULL`.

### 4.6 `t_content_share` (baru)

`(id, content_type, content_id, owner_org_id, target_org_id NULL, share_token_hash NULL, expires_at NULL, created_by, created_at)`. `target_org_id` terisi = dibagikan ke organisasi tertentu; token terisi = dibagikan lewat tautan.

### 4.7 Attempt

`t_attempt` dan `t_practice_attempt`: tambah `organization_id` (organisasi pengguna saat mengerjakan). Riwayat tidak berubah ketika pengguna pindah organisasi.

### 4.8 `t_org_invite` (baru)

`(id, organization_id, token_hash, role, invited_email NULL, class_id NULL, max_uses, used_count, expires_at, created_by, revoked_at)`. Token disimpan sebagai hash. `role` hanya `SISWA` atau `GURU`; undangan `GURU` **wajib** `invited_email`, `max_uses = 1`, dan hanya dapat dibuat Admin Organisasi/Super Admin. Peran `ADMIN` tidak pernah lewat undangan (hanya pengangkatan, lihat 6.7).

### 4.9 Tabel Pendukung

- `t_email_token(id, user_id, purpose, token_hash, expires_at, used_at)` — `VERIFY_EMAIL` \| `RESET_PASSWORD`.
- `t_email_outbox(id, to_email, template, payload JSONB, status, attempts, last_error, created_at, sent_at)` — antrean pengiriman (lihat 6.6).
- `t_refresh_token(id, user_id, token_hash, device, expires_at, revoked_at)` — sesi yang dapat dicabut.
- `t_ai_usage_log(id, organization_id, user_id, usage_date, kind, created_at)`, index `(organization_id, usage_date)`.
- `t_rate_limit(key, attempt_count, window_start, locked_until)` — penyimpan hitungan gagal login/kode gabung/resend di PostgreSQL agar tetap konsisten pada environment serverless (lihat Bagian 15).
- **`t_audit_log` sudah ada (v8)** dengan kolom `id, actor_id, actor_username, actor_role, action, target_type, target_id, detail, created_at`. **Jangan membuat ulang.** Migrasi Multi-Tenant hanya **menambah kolom**: `organization_id INTEGER NULL REFERENCES t_organization(id)` (+ index `(organization_id, created_at)`), `ip VARCHAR(64) NULL`, dan `meta JSONB NULL`; nama kolom lama dipertahankan. Backfill `organization_id` aksi lama ke Sekolah Utama. `GET /api/admin/audit-logs` dan `record_audit_log()` (`backend/audit_log.py`) diubah agar menyimpan dan memfilter `organization_id` (Admin Organisasi hanya melihat log organisasinya; Super Admin melihat semua).

### 4.10 Migrasi Data Lama (Zero Data Loss)

1. Buat organisasi `Platform` dan `Sekolah Utama` (`slug='sekolah-utama'`, `SCHOOL`).
2. Admin utama yang sudah ada → `is_super_admin = TRUE`; admin lain → `ADMIN` di Sekolah Utama saja.
3. Semua `GURU`/`SISWA`/admin lama → `organization_id` = Sekolah Utama.
4. Semua `t_question`, `t_tryout`, `t_practice`, `t_attempt`, `t_practice_attempt` lama → `organization_id` Sekolah Utama, `visibility = 'PRIVATE'`.
5. Paket lama yang ingin dibuka untuk umum ditandai `PUBLIC` manual oleh Super Admin setelah migrasi (tidak otomatis).
6. Backup penuh, uji migrasi pada branch staging/salinan Neon sebelum produksi.
7. Skrip verifikasi: jumlah baris sebelum/sesudah, tidak ada `organization_id` kosong, tidak ada user tanpa organisasi, migrasi aman dijalankan dua kali.

---

## 5. Peran, Hak Akses, & Isolasi Data

### 5.1 Matriks Peran

| Aksi / Resource | Super Admin | Admin Organisasi | Guru | Siswa Organisasi | Pengguna Umum |
|---|---|---|---|---|---|
| Pengaturan sistem, AI provider, `SECRET_KEY`, DB, backup | Ya | Tidak | Tidak | Tidak | Tidak |
| Kelola daftar organisasi & kuota AI | Ya | Tidak | Tidak | Tidak | Tidak |
| Ajukan pendaftaran organisasi baru | - | - | - | - | Ya (email terverifikasi) |
| Tinjau pengajuan organisasi (setujui/tolak) | Ya | Tidak | Tidak | Tidak | Tidak |
| Undang guru, angkat anggota jadi guru/admin | Ya | Org sendiri | Tidak | Tidak | Tidak |
| Kode gabung, undangan, setujui/tolak permintaan gabung | Ya | Org sendiri | Setujui/tolak (org sendiri) | Tidak | Tidak |
| Kelola anggota (tambah/impor/nonaktif/reset password) | Semua | Org sendiri | Lihat anggota kelasnya | Tidak | Tidak |
| Kelola kelas & penugasan paket | Semua | Org sendiri | Kelas yang diampu | Tidak | Tidak |
| Bank soal & paket `PRIVATE`/`SHARED` | Semua | Org sendiri | Org sendiri | Kerjakan yang ditugaskan | Tidak |
| Ajukan paket ke `PUBLIC` (jika `allow_content_sharing`) | Langsung | Ya | **Ya** | Tidak | Tidak |
| Moderasi pengajuan `PUBLIC` | Ya | Tidak | Tidak | Tidak | Tidak |
| Clone paket `PUBLIC`/`SHARED` ke bank sendiri | Ya | Ya | Ya | Tidak | Tidak |
| Kerjakan paket `PUBLIC` | Ya | Ya | Ya | Jika `allow_public_content` | Ya (email terverifikasi) |
| Rekap nilai & laporan butir soal | Semua | Org sendiri | Paket/kelas sendiri | Riwayat pribadi | Riwayat pribadi |
| Generate soal AI | Ya | Ya (kuota org) | Ya (kuota org) | Tidak | Tidak |
| Monitor Ujian Real-Time (`live-monitor`) | Semua | Org sendiri | Paket yang dibuat/diampu | Tidak | Tidak |
| Jadwal buka–tutup & PIN tryout | Semua | Org sendiri | Paket miliknya | Memasukkan PIN saat memulai | Memasukkan PIN saat memulai |
| Bookmark soal & Latihan Ulang Soal Salah | - | - | - | Ya (soal yang pernah dikerjakan/di-bookmark dan masih dalam cakupan organisasinya) | Ya (paket `PUBLIC`) |
| Analisis Butir Soal | Semua | Org sendiri | Paket miliknya | Tidak | Tidak |
| Log Aktivitas (`audit-logs`) | Semua organisasi | Org sendiri | Tidak | Tidak | Tidak |
| Tab Pengaturan **AI, Keamanan, Database, Backup** | Ya | Tidak | Tidak | Tidak | Tidak |

### 5.2 `backend/tenant_scope.py`

- `is_super_admin(user)`: `user.is_super_admin`.
- `require_super_admin`, `require_org_role(*roles)`, `require_verified_email` (untuk pengguna umum).
- `apply_org_filter(query, model, user)`: super admin lolos; selain itu `model.organization_id == user.organization_id`.
- `apply_student_content_filter(query, model, user, org)`: konten organisasi sendiri yang ditugaskan; ditambah `visibility == 'PUBLIC'` bila `org.allow_public_content` (pengguna umum: selalu `PUBLIC`); ditambah konten `SHARED` yang ditujukan ke organisasinya.
- `can_manage_content(user, item)`: pemilik organisasi + peran memadai; nilai `PUBLIC` hanya lewat Super Admin atau alur moderasi.
- Organisasi yang `is_active = FALSE` → seluruh anggotanya ditolak (`403`) kecuali Super Admin.
- **Daftar endpoint existing yang wajib melewati `tenant_scope.py` (jangan ada yang terlewat):**
  - `routers/questions.py`, `tryouts.py`, `practices.py`: semua daftar/detail/ubah/hapus, termasuk `live-monitor`, `item-analysis`, `leaderboard`, dan bank soal untuk wizard tryout/latihan.
  - `routers/student.py`: daftar tryout, `start`, `submit`, riwayat, `bookmarks`, `review-practice/summary|questions|check` (gunakan `apply_student_content_filter` agar `question_id` dari organisasi lain tidak dapat diakses), analisis kelemahan siswa.
  - `routers/admin.py`: laporan, `audit-logs`; `routers/teacher.py`, `students.py`, `teachers.py`, `subjects.py`, `users.py`, `notifications.py`, `image_import.py`.
  - `routers/settings.py` dan `system.py`: seluruhnya `require_super_admin` (AI, SECRET_KEY, database, backup, status sistem).
  - Pengecekan PIN/jadwal tryout (`start_tryout`) tetap berlaku setelah filter organisasi.
- **`DEMO_VIEWER` (`backend/demo_access.py`)**: tetap read-only; dilarang mengakses endpoint baru yang berisi data sensitif/PII seperti `t_org_application` (berisi nomor WhatsApp pemohon), `t_join_request`, `t_email_outbox`, `t_org_invite`, maupun `t_audit_log`, dan data organisasi tidak boleh tampil tanpa penyamaran identitas. Arah pengembangan demo (organisasi/database contoh terisolasi, tombol demo satu klik opsional, dan pratinjau layar ujian siswa) dicatat di [RENCANA_DEMO_READONLY.md](RENCANA_DEMO_READONLY.md).

### 5.3 Row Level Security (lapis kedua)

- Aktifkan RLS pada tabel ber-`organization_id`; setiap request menjalankan `SET LOCAL app.current_org` dan `app.is_super_admin`.
- Policy: `USING (organization_id = current_setting('app.current_org')::int OR current_setting('app.is_super_admin') = 'true')`, ditambah klausa `visibility = 'PUBLIC'` untuk pembacaan tabel konten.
- Pakai role DB aplikasi yang **bukan owner** tabel; pastikan setting direset per transaksi.
- Rilis setelah filter aplikasi stabil; uji dulu di staging.

---

## 6. Login, Registrasi, & Sesi

### 6.1 Login

- Input tunggal **Username atau Email** + password (bcrypt).
- Siswa tanpa email: dibuat guru/admin atau impor massal, `must_change_password = TRUE`; reset password oleh guru/admin.
- Login Google (OAuth) bersifat opsional di tahap akhir.

### 6.2 Registrasi Mandiri (Pengguna Umum)

1. `POST /api/auth/register`: `full_name`, `email`, `password`, persetujuan Syarat & Privasi, token Turnstile; **`join_code` opsional**.
2. Akun dibuat dengan `email_verified_at = NULL`, `organization_id = Platform`, `role = SISWA` (beserta baris profil `t_student`).
3. Email verifikasi (tautan sekali pakai, kedaluwarsa 24 jam).
4. **Sebelum terverifikasi**: boleh login, melihat katalog, dan melihat profil, tetapi **tidak dapat memulai/mengirim attempt** (guard `require_verified_email`, respons `403` dengan kode `EMAIL_NOT_VERIFIED`). Frontend menampilkan banner + tombol kirim ulang.
5. Bila mendaftar dengan `join_code`, permintaan gabung dibuat setelah akun ada (mengikuti `join_policy`).

> Aturan verifikasi berlaku untuk akun yang mendaftar sendiri. Akun siswa buatan guru/admin (tanpa email) dianggap tepercaya oleh organisasinya dan tidak diwajibkan verifikasi email. **Pengecualian**: akun `GURU`, `ADMIN`, dan Super Admin wajib email terverifikasi (K11).

### 6.3 Bergabung ke Organisasi

| Jalur | Perilaku |
|---|---|
| **Kode gabung** (`POST /api/student/join-organization`) | `APPROVAL` (default) → buat `t_join_request` `PENDING`, notifikasi ke admin/guru; `AUTO` → langsung berpindah; `CLOSED` → ditolak |
| **Tautan undangan** | Token berbatas waktu & jumlah pakai, dapat menetapkan kelas; langsung disetujui |
| **Dibuat/diimpor admin** | Satu per satu atau CSV/Excel (nama, username/email, kelas); sandi awal otomatis, dapat diunduh sekali |

Aturan: satu `PENDING` per pengguna; pengguna sudah di organisasi lain harus **keluar dulu** (`POST /api/student/leave-organization`, kembali ke Platform) sebelum mengajukan gabung baru; rate-limit percobaan kode (per IP dan akun); pesan galat seragam; semua dicatat di audit log.

### 6.4 Sesi

- JWT akses berumur pendek (15–30 menit) berisi `sub`, `org_id`, `role`, `tv` (`token_version`); **refresh token** disimpan hash-nya dan dapat dicabut (logout semua perangkat, ganti/reset password).
- **Kebijakan sesi tunggal vs multi-perangkat**: pertahankan aturan satu sesi ujian aktif (`active_session_id` / attempt lock) untuk mencegah joki atau pengerjaan paralel di dua perangkat saat ujian berlangsung; untuk sesi aplikasi biasa, tentukan secara konsisten apakah `active_session_id` tetap global atau digantikan rotasi `t_refresh_token` di luar sesi ujian.
- Perubahan `organization_id`/status/peran (pindah organisasi, suspend, naik/turun peran) menaikkan `token_version` di `t_user` dan mencabut refresh token sehingga token lama ditolak seketika.

### 6.5 Lupa Password & Keamanan

- `forgot-password` (respons selalu sama), `reset-password` dengan token sekali pakai (30–60 menit), cabut semua refresh token setelah reset.
- Rate-limit login/register/resend + lockout sementara bertahap.
- Kebijakan password minimal; `autoComplete` benar pada form.
- **Turnstile/CAPTCHA wajib** pada `/register` dan `/forgot-password` sebelum go-live publik.

### 6.6 Email lewat Gmail

- Kirim lewat SMTP `smtp.gmail.com:587` (STARTTLS) dengan **App Password** (akun Gmail harus mengaktifkan verifikasi 2 langkah). Simpan kredensial di variabel lingkungan (`SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`), jangan di repo; hanya Super Admin yang boleh mengubahnya.
- Bungkus dalam `backend/email_service.py` dengan satu antarmuka `send_email(to, template, context)`, sehingga bila nanti pindah ke Brevo/Resend/SMTP domain sendiri tidak perlu mengubah router.
- Kirim lewat **antrean** (`t_email_outbox` + worker/background task) dengan retry dan batas kirim harian, agar pendaftaran tidak gagal saat Gmail menolak/melambat. Pastikan worker **memeriksa dan memproses ulang item `PENDING`/`RETRY` saat aplikasi startup** agar email tidak tertinggal di antrean setelah server backend restart.
- **Batasan Gmail**: akun Gmail biasa dibatasi kira-kira 500 penerima per hari (akun Workspace lebih besar). Karena verifikasi email wajib, lonjakan pendaftar (mis. satu kelas sekaligus) dapat menghabiskan kuota. Mitigasi: batasi kirim ulang verifikasi (mis. 1x/menit, maks 5x/hari per akun), pantau counter harian, dan tampilkan pesan yang jelas bila antrean tertunda.
- Email dari alamat Gmail pribadi lebih mudah masuk Spam; gunakan subjek/isi sederhana dan sertakan tautan salinan di layar ("tidak menerima email? cek folder Spam").
- Bila pendaftar berkembang, rencanakan pindah ke SMTP domain sendiri (mis. di bawah `pojokberkah.online`) dengan SPF/DKIM.

### 6.7 Pendaftaran Organisasi, Guru, dan Admin

**A. Pendaftaran sekolah/komunitas: ajukan, tinjau, aktif**

Saluran pengajuan adalah **form di dalam aplikasi** (`/daftar-organisasi`), bukan WhatsApp/email manual. Tautannya ada di menu profil pengguna umum, di halaman login, dan di katalog publik.

1. Pemohon login sebagai pengguna umum dengan **email terverifikasi** (belum punya akun: daftar dulu). Pemohon harus berada di organisasi Platform; bila sudah di organisasi lain, keluar dulu.
2. Pemohon mengisi form (nama organisasi, jenis, kota, WhatsApp, tujuan, perkiraan jumlah anggota) + Turnstile. Sistem memberi peringatan bila nama/slug mirip organisasi yang sudah ada.
3. Tersimpan di `t_org_application` dengan status `PENDING`. Pemohon dapat melihat status, mengedit, atau membatalkan selama `PENDING` (halaman *Status Pengajuan*).
4. **Pemberitahuan ke Super Admin**: (a) antrean *Pengajuan Organisasi* dengan lencana jumlah di portal Super Admin (sumber utama), (b) email lewat `email_service.py`, (c) opsional notifikasi Telegram/WhatsApp lewat Notification Hub bila sudah tersedia (dipanggil lewat satu fungsi `notify()` agar saluran mudah ditambah).
5. Super Admin meninjau, bila perlu menghubungi pemohon lewat WhatsApp, lalu **setujui** atau **tolak** (alasan wajib). Target peninjauan 1–3 hari; pengajuan `PENDING` lebih dari 3 hari ditandai di antrean.
6. Saat **disetujui**, dalam satu transaksi: buat `t_organization` (`join_policy = APPROVAL`, `join_code` otomatis, `allow_public_content = TRUE`, `allow_content_sharing = FALSE`, `ai_daily_limit` awal), pindahkan pemohon ke organisasi itu dengan `role = ADMIN`, isi `created_organization_id`, catat audit log, kirim email hasil. Saat **ditolak**: kirim email berisi alasan.
7. Jalur manual Super Admin (`POST /api/organizations`) tetap ada untuk pilot atau organisasi yang didaftarkan langsung.

**B. Guru: tidak boleh mendaftar sendiri**

| Jalur | Cara kerja |
|---|---|
| Dibuat Admin Organisasi | Admin mengisi nama + email + sandi awal (`must_change_password`); email wajib dan harus diverifikasi lewat tautan |
| Undangan khusus guru | Admin membuat undangan `role = GURU` terikat `invited_email`, sekali pakai, kedaluwarsa. Calon guru membuka tautan, login/daftar dengan **email yang sama** (terverifikasi), lalu langsung menjadi `GURU` organisasi tersebut |
| Diangkat dari anggota | Anggota (`SISWA`) dengan email terverifikasi diubah perannya menjadi `GURU` oleh Admin Organisasi (sekaligus memastikan profil `t_teacher` dibuat) |

Impor CSV guru: kolom email wajib; sistem mengirim undangan, bukan sandi.

**C. Admin sekolah/komunitas**

- Admin pertama: otomatis dari pengajuan organisasi yang disetujui.
- Admin tambahan: hanya lewat **pengangkatan** oleh Admin Organisasi yang ada atau Super Admin (`PATCH /api/org/members/{id}` dengan `role = ADMIN`); tidak ada undangan peran `ADMIN`.
- Admin terakhir sebuah organisasi tidak boleh diturunkan, dihapus, atau keluar; Super Admin dapat menetapkan admin pengganti bila akunnya hilang.
- Super Admin hanya dibuat lewat server (`python -m backend.scripts.create_super_admin`), tidak ada endpoint/UI untuk itu.

**D. Aturan umum perubahan peran**

- Setiap pembuatan/pengangkatan/penurunan peran dicatat di `t_audit_log`.
- Setelah peran berubah, token lama pengguna dicabut (naikkan `token_version` / cabut refresh token) agar hak akses baru berlaku seketika.
- Pengangkatan ditolak bila anggota belum punya email terverifikasi.
- Admin/guru yang diturunkan menjadi `SISWA` kehilangan hak mengelola, tetapi konten yang pernah dibuat tetap milik organisasi.

---

## 7. Rancangan Endpoint API

### 7.1 Auth (`routers/auth.py`)

`POST /api/auth/register`, `login`, `refresh`, `logout`, `verify-email`, `resend-verification`, `forgot-password`, `reset-password`, `change-password`; `GET /api/auth/me` (profil + organisasi + status verifikasi + permintaan gabung aktif).

### 7.2 Gabung Organisasi

- Pengguna: `POST /api/student/join-organization`, `POST /api/student/leave-organization`, `POST /api/student/join-requests/{id}/cancel`, `POST /api/invites/accept`.
- Admin/Guru organisasi: `GET /api/org/join-requests`, `POST /api/org/join-requests/{id}/approve|reject`.
- Admin Organisasi: `GET/PATCH /api/org/members`, `POST /api/org/members/import`, `POST /api/org/members/{id}/reset-password`, `GET/POST/DELETE /api/org/invites`.

### 7.3 Organisasi (`routers/organizations.py`)

- Super Admin: `GET/POST /api/organizations`, `PATCH /api/organizations/{id}`, `POST /api/organizations/{id}/rotate-code`.
- Admin Organisasi: `GET/PATCH /api/organizations/mine` (`join_policy`, izin konten), `POST /api/organizations/mine/rotate-code`.
- Pengajuan organisasi (pengguna umum terverifikasi): `POST /api/org-applications`, `GET /api/org-applications/mine`, `PATCH /api/org-applications/{id}` (selama `PENDING`), `POST /api/org-applications/{id}/cancel`.
- Super Admin: `GET /api/moderation/org-applications`, `POST /api/moderation/org-applications/{id}/approve|reject`.
- Admin Organisasi: `POST /api/org/invites` dengan `role` `SISWA|GURU` (`GURU` wajib `invited_email`); `PATCH /api/org/members/{id}` untuk mengubah peran (validasi email terverifikasi dan aturan admin terakhir).

### 7.4 Kelas

CRUD kelas, `POST /api/classes/{id}/members`, `POST /api/tryouts/{id}/assign` (kelas, jadwal, batas percobaan).

**Relasi dengan jadwal & PIN tryout yang sudah ada (v6):**

- `t_tryout.start_at`/`end_at` adalah **jendela global** paket; penugasan ke kelas boleh menetapkan jendela **yang sama atau lebih sempit** (validasi: jadwal kelas harus berada di dalam jendela global).
- Siswa hanya dapat **memulai** attempt baru bila waktu sekarang berada di dalam irisan kedua jendela; attempt `IN_PROGRESS` tetap dapat dilanjutkan sesuai perilaku saat ini.
- `t_tryout.access_code` (PIN) tetap di level paket dan berlaku untuk semua kelas; PIN tidak dikirim ke siswa/pengguna umum maupun `DEMO_VIEWER` (hanya Admin/Guru pemilik).
- Batas percobaan dan jadwal per kelas disimpan pada tabel penugasan (`t_tryout_assignment`), bukan menambah kolom baru di `t_tryout`.

### 7.5 Konten & Berbagi

- `questions.py`, `tryouts.py`, `practices.py`: filter `apply_org_filter`; `visibility='PUBLIC'` hanya lewat Super Admin/moderasi.
- `POST /api/{tryouts|practices|questions}/{id}/share`, `.../submit-public` (guru, admin org), `.../clone`.
- Super Admin: `GET /api/moderation/public-requests`, `POST /api/moderation/{id}/approve|reject` (dengan alasan; pengaju mendapat pemberitahuan).
- `GET /api/catalog` (katalog `PUBLIC`, filter mapel/jenjang/pencarian).

### 7.6 Siswa & Attempt

`student.py` dan `attempts.py`: validasi `start`/`submit` via `apply_student_content_filter` + `require_verified_email` (pengguna umum), validasi jadwal/PIN/batas percobaan, auto-save jawaban, leaderboard terisolasi.

Endpoint **bookmark** dan **review-practice** (`/api/student/bookmarks*`, `/api/student/review-practice/*`) juga memakai `apply_student_content_filter` serta `require_verified_email` untuk pengguna umum; `t_student_bookmark` diberi `organization_id` (atau divalidasi lewat soal) sehingga bookmark ke soal yang tidak lagi dapat diakses (pindah organisasi, paket dicabut) disaring dari daftar tanpa menghapus datanya.

### 7.7 Sistem

`settings.py`, `system.py`: hanya `require_super_admin` (SECRET_KEY, API key AI, kredensial SMTP, backup, status infrastruktur).

---

## 8. Antarmuka Frontend (`frontend/src/`)

Tetap mengikuti `App.css`, `settings.css`, skala tipografi `AGENTS.md`, dan praktik form modern.

1. **Katalog publik** (opsional, tanpa login): daftar paket `PUBLIC` ringkas + ajakan daftar.
2. **Login (`LoginForm.jsx`)**: "Username atau Email", lihat password, tautan *Lupa password* dan *Daftar*.
3. **Register (`/register`)**: layout split selaras `LoginForm`; data akun + persetujuan Syarat & Privasi + Turnstile; kolom opsional "Punya kode sekolah/les?".
4. **Verifikasi email**: halaman hasil tautan; banner "Email belum terverifikasi" dengan kirim ulang (ada jeda) dan petunjuk cek Spam.
5. **Portal Siswa**: badge asal paket `Umum` / `Sekolah` / `Dibagikan`; kartu **Organisasi Saya** (nama organisasi atau "Mode Umum", gabung dengan kode, status *Menunggu persetujuan*, batalkan, keluar); riwayat & analisis pribadi (skor per mapel/topik, tren); jadwal paket yang ditugaskan.
6. **Portal Guru**: permintaan gabung masuk (setujui/tolak), kelas, penugasan paket, rekap per kelas, pemilih visibilitas, tombol **Clone** dan **Ajukan ke Publik** (dengan status pengajuan).
7. **Portal Admin Organisasi**: Profil, Sekolah/Group (kode gabung, `join_policy`, undangan, izin konten publik & berbagi), Anggota (impor CSV, reset password), Kelas, Laporan. Tab sistem global disembunyikan.
8. **Portal Super Admin**: **antrean Pengajuan Organisasi** (lencana jumlah, detail pemohon, tombol setujui/tolak dengan alasan), Organisasi & kuota AI, moderasi `PUBLIC`, audit log, pengaturan sistem (termasuk SMTP).
9. **Mobile-first untuk ujian**: auto-save, indikator koneksi.
10. **Daftarkan Sekolah/Komunitas (`/daftar-organisasi`)**: form pengajuan, peringatan nama mirip, dan halaman **Status Pengajuan** (menunggu/disetujui/ditolak beserta alasan).
11. **Terima undangan guru**: halaman hasil tautan undangan yang memandu login/daftar dengan email yang diundang. Admin Organisasi mendapat menu **Undang Guru** dan aksi **Ubah Peran** pada daftar anggota.

### 8.1 Landing Page, Panduan Penggunaan, dan Alur Masuk

**Prinsip**: landing page adalah *etalase dan pusat informasi*, bukan tempat login. Login, register, dan seluruh fungsi akun tetap di aplikasi (`tryout.pojokberkah.online`). Landing hanya memuat tombol yang menautkan ke sana.

> **Status (Revisi 3.3):** tautan *Tentang aplikasi* dan *Bantuan* di `/login` serta sanitasi `?next=` (`frontend/src/utils/safeNext.js`, `ProtectedRoute` mengirim `/login?next=<path>`) **sudah selesai** (Tahap 1 pada [INTEGRASI_POJOKBERKAH.md](INTEGRASI_POJOKBERKAH.md)). Rute `/register`, `/lupa-password`, `/reset-password`, `/daftar-organisasi`, dan `/verifikasi-email` menunggu Tahap 3–4 di Bagian 12.

**Arsitektur**

> Catatan K13: bila `pojokberkah.online` bertindak sebagai hub beberapa layanan, halaman utamanya tetap milik hub dan memuat kartu menuju layanan TKA. Landing TKA berada di `/tryout`. Bila suatu saat TKA dipindah ke subdomain di bawah `pojokberkah.online`, hanya URL tombol Daftar/Masuk yang perlu diganti; tidak ada perubahan alur.

| Komponen | Letak | Alasan |
|---|---|---|
| Landing page + `/bantuan` + Syarat + Privasi | Situs statis di **`pojokberkah.online`** (keputusan K13), dengan halaman TKA di `pojokberkah.online/tryout` | Ringan, ramah SEO dan pratinjau tautan, tetap online saat backend sedang restart/pemeliharaan |
| Aplikasi (login, register, dashboard, ujian) | `tryout.pojokberkah.online` (SPA React) | Sesi, token, dan data hanya ada di sini |

**Alur masuk (tidak wajib lewat landing)**

| Skenario | Perilaku |
|---|---|
| Pengguna rutin membuka alamat aplikasi / bookmark / ikon di layar HP | Belum login → langsung `/login`; sudah login → dashboard. **Tidak melewati landing** |
| Pengunjung baru (mesin pencari, promosi, tautan dibagikan) | Landing → tombol **Daftar** (`/register`) atau **Masuk** (`/login`) di aplikasi |
| Tautan undangan, verifikasi email, reset password, tautan pengajuan | Langsung ke aplikasi; setelah login kembali ke tujuan lewat parameter `next` |
| Pengguna yang sudah login | Tidak diarahkan ke landing; landing hanya dibuka lewat tautan "Tentang/Bantuan" |

Aturan teknis:
- Landing **tidak memuat form login**, tidak menyimpan token/cookie sesi, dan tidak memanggil API otentikasi. Seluruh kredensial hanya diproses aplikasi.
- Parameter `next` hanya menerima **path internal aplikasi** (diawali `/`, bukan `//` atau URL penuh) untuk mencegah open redirect.
- Halaman `/login` dan `/register` aplikasi menyediakan tautan kecil **"Tentang aplikasi / Bantuan"** ke landing, dan landing menyediakan tautan balik.

**Isi landing page (satu halaman)**

1. Hero: satu kalimat penjelasan + tombol **Daftar** dan **Masuk**.
2. Untuk siapa: *Perseorangan* (paket umum, riwayat nilai) dan *Sekolah/Les/Komunitas* (ruang sendiri, kelas, bank soal, rekap nilai).
3. Cara kerja: daftar, verifikasi email, kerjakan paket.
4. Cuplikan beberapa paket `PUBLIC` (statis atau diambil dari endpoint katalog publik read-only).
5. **Daftarkan sekolah/komunitas Anda** → `/daftar-organisasi` (dengan keterangan bahwa pengajuan ditinjau dulu).
6. FAQ: email verifikasi tidak masuk (cek Spam), kode gabung, lupa password, gratis atau tidak.
7. Footer: Syarat Layanan, Kebijakan Privasi, kontak.

**Panduan penggunaan (`/bantuan`)**

Per peran, langkah singkat + tangkapan layar:
- Pengguna umum: daftar, verifikasi email, mengerjakan paket, membaca riwayat.
- Siswa organisasi: bergabung dengan kode, status "menunggu persetujuan", keluar organisasi.
- Guru: bank soal, membuat paket, penugasan ke kelas, rekap nilai, ajukan ke publik.
- Admin organisasi: anggota, undangan guru, kode gabung, pengaturan izin konten.
- Pengajuan sekolah/komunitas: syarat dan alur tinjauan.

Dari aplikasi, sediakan **tautan bantuan kontekstual** (mis. pada banner "Email belum terverifikasi", status "Menunggu persetujuan", halaman impor CSV) yang membuka bagian panduan terkait.

**Teknis landing**

- Statis (HTML/CSS ringan atau generator statis), mobile-first, mengikuti identitas visual aplikasi.
- SEO: `<title>`/meta description, Open Graph, `sitemap.xml`, `robots.txt`; tanpa tracking pihak ketiga pada tahap awal.
- Banner status/pemeliharaan (opsional, diubah manual bila ada pemeliharaan terjadwal).
- Tombol CTA memakai URL absolut ke aplikasi, sehingga landing dan aplikasi dapat dipasang di domain berbeda tanpa pengaturan CORS.
- Syarat Layanan dan Kebijakan Privasi berada di landing dan ditautkan dari form register dan form pengajuan organisasi.
- Tahap lanjut: katalog publik yang dapat diindeks mesin pencari (halaman per paket) agar paket umum menjadi pintu masuk pengunjung baru.

**Perilaku rute aplikasi (frontend)**

- `/` : belum login → `/login`; sudah login → dashboard sesuai peran.
- `/login`, `/register`, `/lupa-password`, `/reset-password`, `/daftar-organisasi`, `/verifikasi-email`: publik (`/daftar-organisasi` meminta login; bila belum, arahkan ke `/login?next=/daftar-organisasi`).
- Rute lain: wajib login; bila belum, arahkan ke `/login?next=<path>`.

---

## 9. Kuota AI, Leaderboard, & Pengamanan

- **Kuota AI**: catat per `(organization_id, tanggal)`; tolak `429` bila melebihi `ai_daily_limit`; endpoint generate hanya untuk `GURU`/`ADMIN`/Super Admin; rate-limit per user. Tanpa plan berbayar, atur kuota per organisasi secara manual oleh Super Admin.
- **Leaderboard**: organisasi → hanya anggota organisasi; umum → nickname/inisial dengan opsi **opt-out**; tidak pernah lintas organisasi.
- **Kode & token**: kode gabung ≥ 8 karakter acak tanpa karakter ambigu (`0/O`, `1/I`); token undangan/reset/verifikasi disimpan sebagai hash dan dapat dicabut.
- **Impor**: batasi ukuran/tipe berkas, validasi baris, laporkan baris gagal tanpa menggagalkan seluruh impor.
- **Audit log**: perubahan peran, persetujuan gabung, penghapusan, rotasi kode, impor massal, moderasi, perubahan pengaturan SMTP/AI.
- **Soft delete**: pengguna/konten dihapus lunak; hapus permanen hanya Super Admin.

---

## 10. Privasi (Ringan)

- Halaman **Syarat Layanan** dan **Kebijakan Privasi** sederhana (data apa disimpan, untuk apa, siapa yang bisa melihat), dengan kotak persetujuan saat daftar.
- Data siswa tidak pernah terlihat lintas organisasi; guru hanya melihat anggota organisasinya.
- Fitur **hapus akun** (soft delete + anonimkan nama pada leaderboard/riwayat publik) dan opt-out leaderboard.
- Jangan mencatat password/token pada log; samarkan email pada log.

---

## 11. Strategi Pengujian

1. **Isolasi lintas tenant (parametrik, wajib di CI)**: user organisasi A mengakses resource organisasi B → `403/404` pada daftar, detail, ubah, hapus, start/submit attempt, leaderboard, ekspor.
2. Tes peran sesuai matriks 5.1.
3. Tes visibilitas: `PRIVATE`/`SHARED`/`PUBLIC`, `allow_public_content` hidup/mati, share dicabut.
4. Tes gabung: `APPROVAL`/`AUTO`/`CLOSED`, satu `PENDING` per user, keluar lalu gabung ulang, kode salah berulang, undangan kedaluwarsa/habis.
5. Tes verifikasi email: pengguna umum belum terverifikasi ditolak `start/submit`, setelah verifikasi lolos; resend dibatasi; token kedaluwarsa/dipakai ulang ditolak.
6. Tes pengajuan publik: guru mengajukan → `PENDING` → Super Admin setujui/tolak → status & visibilitas benar; guru tidak bisa mengubah `visibility` langsung.
7. Tes migrasi pada salinan data produksi dan uji idempotensi.
8. Tes RLS: query tanpa filter aplikasi tidak bocor.
9. Tes email: antrean, retry, batas harian Gmail tercapai (perilaku halus, tidak memblokir registrasi).
10. Uji beban ringan ujian serentak pada server backend dan Neon.
11. Tes pengajuan organisasi: hanya pengguna umum terverifikasi yang bisa mengajukan; satu `PENDING` per pemohon; setujui membuat organisasi + admin pertama secara atomik (gagal sebagian = rollback); tolak mewajibkan alasan; jeda 7 hari berlaku.
12. Tes peran guru/admin: undangan `GURU` hanya berlaku untuk email yang diundang dan sekali pakai; guru tidak bisa mengundang/mengangkat; pengangkatan tanpa email terverifikasi ditolak; admin terakhir tidak bisa diturunkan/dihapus/keluar; token lama ditolak setelah peran berubah.
13. Tes alur masuk: `/` tanpa login → `/login`; tautan mendalam tanpa login → `/login?next=...` lalu kembali ke tujuan; `next` berisi URL eksternal atau `//host` ditolak/diabaikan.

---

## 12. Tahapan Implementasi

| Tahap | Isi | Catatan |
|---|---|---|
| **0. Persiapan pengujian** | Database PostgreSQL **khusus tes** terisolasi (mis. branch Neon/instance lokal), `backend/.env.test`, runner `backend/scripts/run_tests.ps1` yang memilih `.env.test` dan **menolak** berjalan bila `DATABASE_URL` bukan database tes, fixture lintas organisasi | **Wajib sebelum Tahap 1** (lihat `AGENTS.md`: runner saat ini belum mengisolasi database). Tanpa ini tes isolasi Bagian 11 tidak aman dijalankan |
| **1. Fondasi skema** | `t_organization` (+ Platform & Sekolah Utama), `organization_id`/`visibility`/`publish_status` pada konten & attempt, kolom baru `t_user` (termasuk `token_version`), `t_join_request`, `t_org_application`, migrasi data lama, skrip verifikasi | **Paling berisiko**; uji di salinan dulu. Migrasi mulai **v9**; perluas `t_audit_log` yang sudah ada (v8) |
| **2. Isolasi backend** | `tenant_scope.py`, `apply_org_filter` di semua router, Super Admin vs Admin Organisasi, kunci endpoint sistem, guard `DEMO_VIEWER`, tes isolasi CI | Jangan lewati satu router pun |
| **3. Email & auth publik** | `email_service.py` + antrean (Gmail + retry startup), verifikasi email, lupa/ubah password, refresh token, rate-limit, Turnstile, register umum, login username/email, guard `require_verified_email` | Uji batas kirim Gmail |
| **4A. Gabung & undangan** | Kode gabung + `join_policy` (default APPROVAL), antrean persetujuan, tautan undangan (`SISWA`/`GURU`), keluar organisasi, impor CSV siswa/guru | Pastikan sinkron `t_student` / `t_teacher` |
| **4B. Pengajuan organisasi & peran** | `t_org_application` + form `/daftar-organisasi` + antrean moderasi Super Admin, pengangkatan peran, aturan admin terakhir, skrip pembuatan Super Admin | Notifikasi pengajuan: antrean + email dulu, Telegram/WA menyusul |
| **5. Konten & berbagi** | Visibilitas 3 tingkat, clone, share, ajukan-ke-publik (guru/admin) + moderasi Super Admin, katalog publik | `t_subject` tetap global |
| **6. Kelas & penugasan** | `t_class`, penugasan paket (jadwal, batas percobaan), rekap per kelas, auto-save jawaban | |
| **7. Kuota, audit, privasi** | `t_ai_usage_log`, `t_audit_log`, halaman Syarat/Privasi, hapus akun, opt-out leaderboard | |
| **8. Opsional** | RLS PostgreSQL penuh, login Google, pindah email ke domain sendiri | RLS bisa dimajukan bila rilis publik dipercepat |

Setiap tahap harus lolos tes isolasi dan dapat dirilis sendiri. Setelah tiap tahap: catat di `CHANGELOG.md`, jalankan **Pengaturan → Pembaruan Database**, ambil backup sebelum migrasi, dan perbarui panduan alur pengguna di `docs/guides/`.

**Penempatan landing & panduan**: versi minimal (hero, cara kerja, FAQ, Syarat, Privasi, `/bantuan` awal) dikerjakan **bersama Tahap 3** dan harus siap sebelum pendaftaran publik dibuka; panduan per peran dilengkapi seiring Tahap 4-6; katalog publik yang dapat diindeks masuk Tahap 8.

---

## 13. Checklist Go-Live Pendaftaran Publik

- [ ] Database tes terisolasi + runner tes aman tersedia (Tahap 0)
- [ ] Tes isolasi lintas tenant lolos di CI (termasuk `live-monitor`, `item-analysis`, `review-practice`, `bookmarks`, dan `audit-logs`)
- [ ] Backup dan uji pemulihan database sudah dicoba
- [ ] Turnstile aktif di register dan lupa password
- [ ] Verifikasi email dan reset password berfungsi (termasuk skenario email masuk Spam)
- [ ] App Password Gmail terpasang di server, tidak ada kredensial di repo
- [ ] Rate-limit login/register/resend/join-code aktif
- [ ] Syarat Layanan & Kebijakan Privasi terbit
- [ ] Super Admin terpisah dari Admin Organisasi; endpoint sistem terkunci
- [ ] Antrean pengajuan organisasi berfungsi dan Super Admin menerima notifikasi (email minimal)
- [ ] Guru/admin tidak bisa dibuat tanpa email terverifikasi; undangan guru terikat email
- [ ] Landing page, `/bantuan`, Syarat, dan Privasi sudah online; tombol Daftar/Masuk menuju aplikasi dengan benar
- [ ] Parameter `next` pada login hanya menerima path internal (uji open redirect)
- [ ] Landing tidak memuat form login atau menyimpan kredensial
- [ ] Kuota AI per organisasi aktif
- [ ] Audit log mencatat aksi sensitif
- [ ] Pemantauan error dan kapasitas server backend serta Neon aktif

---

## 14. Catatan Risiko yang Perlu Diwaspadai

1. **Kuota Gmail (~500 penerima/hari)** bisa menjadi hambatan pertama saat pendaftaran ramai karena verifikasi email wajib; siapkan antrean dan rencana pindah layanan email.
2. **Satu organisasi per akun**: guru yang mengajar di dua tempat membutuhkan dua akun. Bila ini nanti sering terjadi, skema dapat dinaikkan ke `t_membership` dengan migrasi tambahan; menjaga seluruh akses lewat `tenant_scope.py` membuat perubahan itu terlokalisasi.
3. **Batas storage & koneksi Neon**: penyimpanan gambar soal (`BYTEA`) langsung di PostgreSQL dapat mempercepat penuhnya kuota storage Neon; pantau ukuran tabel soal, aktifkan pooled connection (`-pooler`), dan siapkan migrasi gambar ke object storage bila diperlukan.
4. **Tanpa kebijakan usia**: pengguna kemungkinan banyak yang masih anak-anak; pertahankan pengumpulan data seminimal mungkin (nama, email, nilai) dan jangan menampilkan data pribadi di leaderboard publik.

---

## 15. Penyesuaian Khusus Deployment Vercel + Neon (Tanpa Server Backend Persisten)

> **Target deployment (Revisi 3.3):** (a) **Vercel + Neon** (serverless) untuk produksi publik, dan (b) **Docker `kantor`** (`docker-compose.kantor.yml`, backend + frontend + `backup-scheduler`) untuk server persisten kantor/uji. Penyesuaian di bawah ini hanya berlaku untuk target (a). Pada Docker `kantor`, worker email (`t_email_outbox`), rate-limit, backup `pg_dump`, dan tugas terjadwal dapat berjalan sebagai proses/service biasa tanpa batas serverless; setiap perubahan skema di Neon dan `kantor` harus dijalankan terpisah lewat **Pengaturan → Pembaruan Database**.

Bila seluruh aplikasi (frontend + API backend) dijalankan hanya menggunakan **Vercel** dan **Neon** tanpa server container/VPS yang hidup 24 jam, terapkan 4 penyesuaian berikut:

1. **Pengiriman Email (`t_email_outbox`)**:
   - Vercel Serverless tidak mempertahankan *background worker* setelah HTTP response selesai.
   - Kirim email verifikasi/reset secara sinkron saat request dengan timeout pendek (~5 detik), simpan status ke `t_email_outbox` sebagai catatan, dan sediakan **Vercel Cron** berkala (atau tombol *"Kirim ulang"* oleh user) untuk mencoba ulang item yang gagal/tertunda.
2. **Rate-Limiter Persisten (`t_rate_limit` di Neon)**:
   - Rate-limiter in-memory (`_failed_attempts`) akan ter-reset tiap *cold start* dan tidak terbagi antar instance serverless.
   - Simpan hitungan percobaan gagal (login, `join_code`, kirim ulang email) pada tabel ringan `t_rate_limit` di Neon (atau Redis eksternal seperti Upstash bila trafik tinggi).
3. **Batas Timeout Eksekusi (Generate AI & Impor PDF)**:
   - Batasi jumlah soal per request *Generate Soal AI* (mis. 3–5 soal per panggilan) serta ukuran/jumlah halaman PDF per unggahan agar eksekusi selesai sebelum batas timeout fungsi serverless Vercel.
4. **Backup & Pemulihan Database**:
   - Fitur backup file `pg_dump` lokal tidak tersedia di Vercel Serverless; gunakan fitur **Neon Branching** dan **Point-in-Time Restore (PITR)** dari dashboard Neon untuk backup sebelum migrasi maupun pemulihan data.
