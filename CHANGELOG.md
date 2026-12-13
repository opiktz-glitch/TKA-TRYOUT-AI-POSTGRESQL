# Changelog

Semua perubahan penting pada proyek **TKA-AI (TKA Tryout)** didokumentasikan di dalam file ini.

> Catatan: entri di bawah adalah catatan historis pada saat perubahan dibuat, bukan panduan operasional terkini. Untuk kondisi saat ini, lihat `README.md`, `docs/architecture/ARCHITECTURE.md`, dan `AGENTS.md`. Runner tes backend (`backend/scripts/run_tests.ps1`) kini memaksa `ENV_FILE=.env.test` dan memvalidasi database tes terisolasi lewat `backend/test_guard.py`.

---

## [v05.1] - 2026-12-14 (Mode Hibrida AI BYOK v16, Kode Soal Unik v17, Pratinjau & Salin Selektif Katalog, Penyeragaman UI Auth & Tombol)

### Ditambahkan
- **Mode Hibrida AI Pribadi (BYOK) Default Kuota 0 (Migrasi `v16`)** ([models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [ai_providers.py](backend/ai_providers.py), [ai_quota.py](backend/ai_quota.py), [settings.py](backend/routers/settings.py), [MyAiConfigCard.jsx](frontend/src/components/settings/MyAiConfigCard.jsx), [test_user_ai_byok_v16.py](backend/test_user_ai_byok_v16.py)): tabel `t_user_ai_config` untuk API Key AI pribadi per Admin Sekolah/Guru dengan proteksi anti-SSRF, kuota platform default `0`, dan pemisahan penempatan UI (**Super Admin** → Tab AI Global; **Admin Sekolah** → Tab AI Pribadi; **Guru** → Profil Guru).
- **Kode/Nomor Soal Unik Multi-Tenant (Migrasi `v17`)** ([question_codes.py](backend/question_codes.py), [models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [questions.py](backend/routers/questions.py), [QuestionTable.jsx](frontend/src/components/QuestionTable.jsx), [QuestionFormModal.jsx](frontend/src/components/QuestionFormModal.jsx)): kolom `question_code` unik per organisasi (`uq_question_org_code_lower`), backfill otomatis data lama, generator kode baru otomatis saat menyalin soal, dan badge **Salinan** di Bank Soal.
- **Pratinjau, Salin Selektif & Proteksi Duplikat Katalog Publik** ([content_sharing.py](backend/routers/content_sharing.py), [PublicCatalogPage.jsx](frontend/src/pages/PublicCatalogPage.jsx), [PublicCatalogPage.css](frontend/src/pages/PublicCatalogPage.css)): endpoint `GET /api/catalog/{tryouts|practices}/{id}/preview` dan `GET /api/catalog/cloned-sources`, proteksi *self-clone* di backend & UI (**Milik Anda → Kelola Paket**), pilihan soal via checkbox, opsi simpan soal sebagai **Draf (Nonaktif)**, serta pilihan tujuan salin **Paket Draf** vs **Hanya ke Bank Soal** (`BANK_ONLY`).
- **Komponen Shell Auth Bersama** ([AuthPageShell.jsx](frontend/src/components/AuthPageShell.jsx)): penyeragaman tampilan kartu tunggal yang tenang pada `/login`, `/register`, `/lupa-password`, `/reset-password`, `/verifikasi-email`, dan `/gabung-undangan`, termasuk blok terpisah **Untuk Sekolah & Lembaga → Daftarkan Sekolah** di `/login` dan `/register`.

### Diubah & Diperbaiki
- **Perbaikan Hapus Soal Kembar & Hapus Satuan pada Paket Draf** ([questions.py](backend/routers/questions.py), [test_content_sharing_stage6.py](backend/test_content_sharing_stage6.py)): `BulkDeleteRequest` menerima `int | str`, `find_duplicates` menyaring soal aktif saja, dan baik hapus massal maupun hapus satuan kini melepas relasi paket **Draf** lalu menghapus permanen sekaligus memperbarui `Tryout.total_questions`.
- **Perbaikan Error 500 pada Tab AI (`/api/settings/ai-config`)** ([settings.py](backend/routers/settings.py)): menghapus duplikasi blok `user_ai` pada `_build_unified_ai_response` yang memicu `NameError: current_user`.
- **Standarisasi Sistem Tombol & Panduan Proyek** ([App.css](frontend/src/App.css), [settings.css](frontend/src/components/settings/settings.css), [AiModelTab.jsx](frontend/src/components/settings/AiModelTab.jsx), [PublicCatalogPage.css](frontend/src/pages/PublicCatalogPage.css), [AGENTS.md](AGENTS.md)): menstandarkan `.primary-button`, `.secondary-button`, `.settings-danger-btn` (`inline-flex`, `min-height: 38px`, `border-radius: 8px`, `text-decoration: none`), mengganti preset AI menjadi pill `.settings-preset-btn`, serta mencatat aturan tombol bersama dan kebijakan inspeksi browser terarah di `AGENTS.md`.
- **Penyesuaian Istilah Profil Siswa** ([StudentFormModal.jsx](frontend/src/components/StudentFormModal.jsx), [StudentProfile.jsx](frontend/src/pages/StudentProfile.jsx)): mengganti label `Tingkat / Kelas` & `Rombel` menjadi **Tingkat** dan **Nama Kelas**.

---

## [v05.0] - 2026-12-13 (Multi-Tenant Umum & Sekolah Tahap 0–8, RLS PostgreSQL, Refaktor UI & Hardening Keamanan)

### Ditambahkan
- **Tahap 0 — Pengaman Database Tes Terisolasi** ([test_guard.py](backend/test_guard.py), [run_tests.ps1](backend/scripts/run_tests.ps1), [.env.test.example](backend/.env.test.example)): validasi otomatis `ENV_FILE=.env.test` agar tes backend tidak pernah menyentuh database `.env` produksi; jadwal sinkronisasi database staging dari Neon ([sync_from_neon.py](backend/scripts/sync_from_neon.py)) serta tampilan informasi koneksi database khusus Admin di tab **Pembaruan Database** ([DbSchemaTab.jsx](frontend/src/components/settings/DbSchemaTab.jsx)).
- **Tahap 1 & 2 — Fondasi Skema v9 & Isolasi Tenant** ([models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [tenant_scope.py](backend/tenant_scope.py), [test_migration_v9.py](backend/test_migration_v9.py), [test_tenant_isolation.py](backend/test_tenant_isolation.py)): tabel `t_organization`, `t_join_request`, `t_org_application`, backfill otomatis Platform & Sekolah Utama, pemisahan Super Admin vs Admin Organisasi, serta isolasi `apply_org_filter` di seluruh router dan redaksi `DEMO_VIEWER`.
- **Tahap 3 — Autentikasi Publik, Email, Refresh Token & Turnstile** ([email_service.py](backend/email_service.py), [turnstile.py](backend/turnstile.py), [auth.py](backend/routers/auth.py), [RegisterPage.jsx](frontend/src/pages/RegisterPage.jsx), [VerifyEmailPage.jsx](frontend/src/pages/VerifyEmailPage.jsx), [ForgotPasswordPage.jsx](frontend/src/pages/ForgotPasswordPage.jsx), [ResetPasswordPage.jsx](frontend/src/pages/ResetPasswordPage.jsx), [PublicInfoPages.jsx](frontend/src/pages/PublicInfoPages.jsx), [EmailVerificationBanner.jsx](frontend/src/components/EmailVerificationBanner.jsx), [TurnstileWidget.jsx](frontend/src/components/TurnstileWidget.jsx)): migrasi **v10**, registrasi mandiri, verifikasi email + antrean outbox, lupa/reset kata sandi, rotasi refresh token, Cloudflare Turnstile, serta halaman Bantuan, Syarat, dan Privasi.
- **Tahap 4 — Manajemen Organisasi, Undangan, & Pengajuan Sekolah** ([organizations.py](backend/routers/organizations.py), [OrganizationManagement.jsx](frontend/src/pages/OrganizationManagement.jsx), [OrgApplyPage.jsx](frontend/src/pages/OrgApplyPage.jsx), [AcceptInvitePage.jsx](frontend/src/pages/AcceptInvitePage.jsx)): migrasi **v11** (`t_org_invite`), kode gabung + kebijakan (`APPROVAL`/`AUTO`/`CLOSED`), tautan undangan siswa/guru, pengajuan organisasi + moderasi Super Admin, dan kelola peran anggota.
- **Tahap 5 — Kelas & Penugasan Tryout per Kelas** ([classes.py](backend/routers/classes.py), [ClassManagement.jsx](frontend/src/pages/ClassManagement.jsx), [ClassDetailPanels.jsx](frontend/src/components/classes/ClassDetailPanels.jsx)): migrasi **v12** (`t_class`, `t_class_member`, `t_class_teacher`, `t_tryout_assignment`), jadwal buka-tutup dan batas percobaan per kelas, serta rekap nilai kelas.
- **Tahap 6 — Berbagi Konten Publik, Moderasi, Katalog & Clone** ([content_sharing.py](backend/routers/content_sharing.py), [PublicCatalogPage.jsx](frontend/src/pages/PublicCatalogPage.jsx), [PublicCatalogPage.css](frontend/src/pages/PublicCatalogPage.css)): migrasi **v13** (`t_content_share_request`), pengajuan paket ke katalog publik, moderasi Super Admin, dan salin paket (*clone*) ke bank organisasi.
- **Tahap 7 — Kuota AI per Organisasi, Privasi Leaderboard, Hapus Akun Mandiri & CLI Super Admin** ([ai_quota.py](backend/ai_quota.py), [create_super_admin.py](backend/scripts/create_super_admin.py), [AccountPrivacyCard.jsx](frontend/src/components/settings/AccountPrivacyCard.jsx)): migrasi **v14** (`t_ai_usage_log`, `leaderboard_opt_out`), batas panggilan AI harian per organisasi + indikator visual semantik, penyamaran nama di leaderboard, serta penghapusan/anonimisasi akun mandiri.
- **Tahap 8 — PostgreSQL Row-Level Security (RLS)** ([db_migrations.py](backend/db_migrations.py), [database.py](backend/database.py), [tenant_scope.py](backend/tenant_scope.py), [dependencies.py](backend/dependencies.py), [test_rls_stage8.py](backend/test_rls_stage8.py)): migrasi **v15** (`ENABLE` + `FORCE ROW LEVEL SECURITY`) pada 13 tabel ber-`organization_id` dengan konteks transaction-local (`app.current_org`, `app.is_super_admin`, `app.rls_enforced`) dan listener `after_begin`.

### Diubah & Diperbaiki
- **Hardening Keamanan** ([client_ip.py](backend/client_ip.py), [config.py](backend/config.py), [auth.py](backend/routers/auth.py), [organizations.py](backend/routers/organizations.py), [nginx.kantor.conf](frontend/nginx.kantor.conf), [docker-compose.kantor.yml](docker-compose.kantor.yml), [backend_security_audit.md](docs/security/backend_security_audit.md)): validasi `TRUSTED_PROXIES` sebelum mempercayai header IP proxy, rate-limit `POST /api/auth/delete-my-account`, penambahan `Content-Security-Policy` di Nginx kantor, dan `security_opt: ["no-new-privileges:true"]` di Docker Compose.
- **Refaktor Kualitas Kode & Polish Desain UI** ([OrgSuperAdminPanels.jsx](frontend/src/components/organization/OrgSuperAdminPanels.jsx), [OrgStaffPanels.jsx](frontend/src/components/organization/OrgStaffPanels.jsx), [OrgMembershipPanel.jsx](frontend/src/components/organization/OrgMembershipPanel.jsx), [OrgActionModals.jsx](frontend/src/components/organization/OrgActionModals.jsx), [orgLabels.js](frontend/src/utils/orgLabels.js)): pemecahan `OrganizationManagement.jsx` & `ClassManagement.jsx`, penggantian seluruh `window.confirm`/`window.prompt` menjadi modal standar dengan `busyKey`, pembersihan inline style & `console.error` produksi, pemetaan label Bahasa Indonesia natural, serta tampilan grid khusus Katalog Publik.

---

## [v04.6] - 2026-12-12 (Monitor Ujian, Jadwal & PIN Tryout, Analisis Butir, Review Siswa, Audit Log & Versi Backup)

### Ditambahkan
- **Monitor Ujian Real-Time** ([tryouts.py](backend/routers/tryouts.py), [TryoutLiveMonitorModal.jsx](frontend/src/components/TryoutLiveMonitorModal.jsx), [TryoutTable.jsx](frontend/src/components/TryoutTable.jsx)): endpoint `GET /api/tryouts/{tryout_id}/live-monitor` dan modal monitor peserta (status pengerjaan, progres terjawab, sisa waktu, jumlah pindah tab, pencarian, filter, dan auto-refresh 15 detik; nama peserta dianonimkan untuk `DEMO_VIEWER`).
- **Jadwal Buka–Tutup & PIN/Token Tryout** ([models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [student.py](backend/routers/student.py), [TryoutFormWizardModal.jsx](frontend/src/components/TryoutFormWizardModal.jsx), [StudentTryoutList.jsx](frontend/src/pages/StudentTryoutList.jsx)): migrasi **v6** (`start_at`, `end_at`, `access_code` pada `t_tryout`), validasi jadwal serta modal input PIN saat siswa memulai tryout.
- **Akses Analisis Butir Soal dari Laporan** ([TeacherReport.jsx](frontend/src/pages/TeacherReport.jsx), [AdminReport.jsx](frontend/src/pages/AdminReport.jsx)): membuka [ItemAnalysisModal.jsx](frontend/src/components/ItemAnalysisModal.jsx) langsung dari halaman **Laporan & Analisis** Guru dan Admin.
- **Bookmark Soal & Latihan Ulang Soal Salah** ([models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [question_grading.py](backend/question_grading.py), [student.py](backend/routers/student.py), [StudentHistory.jsx](frontend/src/pages/StudentHistory.jsx), [StudentPractices.jsx](frontend/src/pages/StudentPractices.jsx), [StudentReviewPracticeModal.jsx](frontend/src/components/StudentReviewPracticeModal.jsx)): migrasi **v7** (`t_student_bookmark`), tombol bookmark pada review hasil tryout, serta sesi latihan ulang soal salah & bookmark tanpa mengirim kunci jawaban sebelum dijawab.
- **Grafik Progres & Penguasaan Topik Siswa** ([StudentProgressCharts.jsx](frontend/src/components/StudentProgressCharts.jsx), [StudentHistory.jsx](frontend/src/pages/StudentHistory.jsx)): grafik tren skor 10 tryout terakhir dan progress bar akurasi per `materi` / `sub_materi`.
- **Audit Log Aktivitas Admin & Guru** ([audit_log.py](backend/audit_log.py), [models.py](backend/models.py), [db_migrations.py](backend/db_migrations.py), [admin.py](backend/routers/admin.py), [AuditLogTab.jsx](frontend/src/components/settings/AuditLogTab.jsx)): migrasi **v8** (`t_audit_log`), pencatatan aksi sensitif (tryout, hapus massal soal, konfigurasi AI, keamanan, backup/restore, migrasi), dan tab **Log Aktivitas** di Pengaturan Admin.
- **Kolom Versi Skema pada Daftar Backup** ([backup_postgres.py](backend/scripts/backup_postgres.py), [settings.py](backend/routers/settings.py), [PostgresBackupTab.jsx](frontend/src/components/settings/PostgresBackupTab.jsx)): cache metadata `.meta.json` dan kolom **Skema** (`v5`–`v8`) pada tabel backup tersimpan.

### Diubah
- **Perbaikan Validasi & Tata Letak Tabel Backup** ([backup_postgres.py](backend/scripts/backup_postgres.py), [postgresBackup.css](frontend/src/components/settings/postgresBackup.css)): memperbaiki pengecekan tabel inti ke `t_app_setting` (dari sebelumnya `app_settings`) dan mengatur `table-layout: auto` agar nama file tidak bertumpuk.
- **Aturan Verifikasi Skema di `AGENTS.md`** ([AGENTS.md](AGENTS.md)): mewajibkan verifikasi langsung nama tabel, kolom, dan endpoint dari `backend/models.py` dan router terkait.

---

## [v04.5] - 2026-12-12 (Konfigurasi AI Tunggal, Pengaturan AI & Penguatan Backup/Restore PostgreSQL)

### Ditambahkan
- **Konfigurasi AI Tunggal OpenAI-Compatible** ([ai_providers.py](backend/ai_providers.py), [ai_vision.py](backend/ai_vision.py), [settings.py](backend/routers/settings.py), [schemas.py](backend/schemas.py)): menyatukan konfigurasi AI untuk seluruh fitur (Generate Soal, Pembahasan, Verifikasi, Impor Dokumen, Auto-Tag, dan Impor Gambar) dengan preset `OLLAMA`, `GEMINI`, `OPENAI`, `OPENROUTER`, `GROQ`, dan `CUSTOM` melalui endpoint `GET/PUT /api/settings/ai-config`.
- **Validasi Identitas & Versi Skema Backup PostgreSQL** ([backup_postgres.py](backend/scripts/backup_postgres.py), [settings.py](backend/routers/settings.py)): memastikan file `.dump` hasil backup maupun unggahan restore memuat tabel inti TKA (`t_user`, `t_question`, `t_tryout`, `app_settings`) serta memblokir restore bila versi skema backup lebih baru daripada `TARGET_DB_SCHEMA_VERSION`.
- **Dukungan & Jadwal Backup Docker Kantor** ([Dockerfile](backend/Dockerfile), [docker-compose.kantor.yml](docker-compose.kantor.yml)): memasang `postgresql-client-18` (PGDG), volume persisten `tka_kantor_backups:/app/backups`, dan service `backup-scheduler` harian pada pukul `02:00` WIB (`Asia/Jakarta`).

### Diubah
- **UI Pengaturan AI & Pasca-Restore** ([AiModelTab.jsx](frontend/src/components/settings/AiModelTab.jsx), [useAdminSettings.js](frontend/src/hooks/useAdminSettings.js), [api.js](frontend/src/services/api.js), [PostgresBackupTab.jsx](frontend/src/components/settings/PostgresBackupTab.jsx), [AdminSettings.jsx](frontend/src/pages/AdminSettings.jsx), [settings.css](frontend/src/components/settings/settings.css)): menyederhanakan tab AI menjadi satu kartu **Konfigurasi AI Aktif** dengan status koneksi, preset layanan, hint model, serta indikator perubahan belum disimpan; menyinkronkan `loadDbSchemaStatus()` otomatis setelah restore selesai.
- **Perbaikan Symlink Utilitas PostgreSQL** ([backup_postgres.py](backend/scripts/backup_postgres.py)): mempertahankan nama symlink (`os.path.abspath`) pada `find_postgres_tool()` agar `pg_wrapper` Debian tetap mengenali `pg_dump` dan `pg_restore`.
- **Pembaruan Rencana Arsitektur** ([RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md](docs/plans/RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md)): menambahkan penyesuaian target deployment Vercel + Neon serta menghapus referensi `tzserver`.

---

## [v04.4] - 2026-12-12 (Penyelarasan Sidebar, Kenyamanan Baca Ujian & Standarisasi UI Global)

### Diubah
- **Identitas Sidebar** ([Sidebar.jsx](frontend/src/components/Sidebar.jsx), [App.css](frontend/src/App.css)): mengganti ikon huruf `"T"` menjadi `<IconGraduationCap />`, menyelaraskan `.logo-icon` dan `.logo-title` (`--font-voice`) dengan halaman Login, serta mengubah subjudul menjadi *Tryout & Latihan*.
- **Kenyamanan Baca Layar Ujian & Latihan** ([StudentTryoutAttempt.jsx](frontend/src/pages/StudentTryoutAttempt.jsx), [StudentPracticeAttempt.css](frontend/src/pages/StudentPracticeAttempt.css)): membatasi lebar kolom baca soal hingga `72ch` dan membuat sidebar navigasi soal pada Latihan Mandiri tetap menempel (*sticky*) di layar desktop.
- **Standarisasi UI Global & Aksesibilitas** ([App.css](frontend/src/App.css)): menyeragamkan `.card-header h3`, `.primary-button`, `.secondary-button`, ring `:focus-visible`, serta dukungan `@media (prefers-reduced-motion: reduce)`.

---

## [v04.3] - 2026-12-12 (Hardening Keamanan, Pembaruan Dependensi & Penataan Dokumentasi)

### Ditambahkan
- **HTTP Security Headers**: menambahkan `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, dan `Permissions-Policy` pada middleware FastAPI ([main.py](backend/main.py)) serta konfigurasi Nginx ([nginx.kantor.conf](frontend/nginx.kantor.conf), [nginx.conf](frontend/nginx.conf), [nginx.conf.template](frontend/nginx.conf.template)).
- **Rate-Limit Login Berbasis IP** ([auth.py](backend/routers/auth.py)): menambahkan batas percobaan gagal per IP (`MAX_IP_FAILED_ATTEMPTS = 25`) di samping batas per-username (`MAX_FAILED_ATTEMPTS = 5`).

### Diubah
- **Hardening Docker & CORS**: menjalankan container backend sebagai non-root user `appuser` ([Dockerfile](backend/Dockerfile)), memperketat `allow_methods`, `allow_headers`, dan `allow_origin_regex` (`APP_MODE != "production"`) pada `CORSMiddleware` ([main.py](backend/main.py)), serta memperbarui [.dockerignore](.dockerignore) dan [.gitignore](.gitignore) (`.ruff_cache/`).
- **Pembaruan Dependensi**: menjalankan `npm audit fix` pada `frontend/` (`0 vulnerabilities`) dan memperbarui `Pillow==13.0.0`, `PyJWT==2.15.0`, `pypdf==6.21.4`, dan `python-multipart==0.0.31` di [requirements.txt](backend/requirements.txt).
- **Kualitas Kode Frontend**: mengganti silent catch `getDbSchemaStatus()` di [useDashboard.js](frontend/src/hooks/useDashboard.js) menjadi `console.warn` dan menyederhanakan loader di [useAdminSettings.js](frontend/src/hooks/useAdminSettings.js) melalui helper `runWithStatus()`.
- **Penataan Dokumentasi & Root**: mengelompokkan dokumen ke `docs/architecture/`, `docs/deployment/`, `docs/guides/`, `docs/plans/`, dan `docs/security/`, memindahkan `ERD.mermaid`, menghapus `USER_MANUAL.pdf` dan `schema.sql` dari root, serta memperbarui seluruh tautan referensi.

---

## [v04.2] - 2026-12-07 (Pembaruan UI Login, Tipografi Utama & Panduan Frontend)

### Ditambahkan
- **Desain Ulang Halaman Login** ([LoginForm.jsx](frontend/src/components/LoginForm.jsx), [LoginForm.css](frontend/src/components/LoginForm.css)):
  - Menggunakan tata letak split asimetris dengan panel identitas **TKA Tryout** (`--ink` + aksen grid halus) dan panel formulir rata kiri yang bersih serta responsif untuk mobile (`<= 860px`).
  - Menambahkan tombol tampilkan/sembunyikan kata sandi (`IconEye` / `IconEyeOff`, `aria-pressed`), dukungan `autoComplete` (`username` & `current-password`), validasi `required`, banner info berbasis token, serta copywriting Bahasa Indonesia yang konsisten.
- **Panduan UI di `AGENTS.md`** ([AGENTS.md](AGENTS.md)): menambahkan aturan penggunaan skill `frontend-design` dan standar skala tipografi/kontrol UI.

### Diubah
- **Tipografi & UI Utama** ([index.html](frontend/index.html), [App.css](frontend/src/App.css), [Header.jsx](frontend/src/components/Header.jsx)):
  - Menggunakan `Plus Jakarta Sans` sebagai font utama `body` (menggantikan `Arial`), menerapkan `--font-voice` (`Fraunces`) pada `.welcome-section h1`, dan `tabular-nums` pada `.stat-value`.
  - Melengkapi `PAGE_TITLES` dan `getPageTitle()` di `Header.jsx` untuk rute `/practices`, `/student/practices`, `/student/practice/`, dan `/teacher/profile`.
  - Memperjelas indikator menu aktif `.menu-item.active` (teks `--ink`, bar kiri `--accent`, ikon `--accent-hover`, ring `:focus-visible`) dan merapikan padding `.content` (`scrollbar-gutter: stable`).

---

## [v04.1] - 2026-12-03 (Pembaruan Dashboard Siswa/Guru/Admin, Penyelarasan UI & Tabel Aksi)

### Ditambahkan
- **Integrasi Modul Latihan pada Dashboard**:
  - **Dashboard Siswa** ([StudentDashboard.jsx](frontend/src/components/dashboard/StudentDashboard.jsx), [student.py](backend/routers/student.py)): menambahkan kartu pratinjau **Latihan Mandiri**, tombol pintas ke `/student/practices`, serta tautan aksi *"Latih mapel ini →"* pada mata pelajaran paling lemah.
  - **Dashboard Guru** ([TeacherDashboard.jsx](frontend/src/components/dashboard/TeacherDashboard.jsx), [teacher.py](backend/routers/teacher.py)): menambahkan ringkasan paket Latihan, jumlah soal tanpa pembahasan, badge **Status AI** (`aiCardStatus`), serta shortcut ke **Kelola Latihan** (`/practices`) dan **Laporan & Analisis** (`/teacher/reports`).
  - **Dashboard Admin** ([AdminDashboard.jsx](frontend/src/components/dashboard/AdminDashboard.jsx), [admin.py](backend/routers/admin.py)): menambahkan ringkasan **Paket Latihan Mandiri**, proporsi sumber soal aktif (**Manual** vs **AI**), tautan mapel di **Komposisi Bank Soal**, serta akses cepat ke **Laporan & Analisis** dan **Status Sistem & AI**.

### Diubah
- **Penyelarasan Tab Database Pengaturan** ([DbSchemaTab.jsx](frontend/src/components/settings/DbSchemaTab.jsx)): menyamakan gaya kartu, tipografi, peringatan, dan tombol aksi dengan tab **Keamanan** (`settings.css`).
- **Tata Letak Filter & Tabel Manajemen**: menyederhanakan filter Bank Soal menjadi 2 baris ([QuestionFilters.jsx](frontend/src/components/QuestionFilters.jsx)), memperlebar kolom teks soal ([QuestionTable.jsx](frontend/src/components/QuestionTable.jsx)), dan menata tombol aksi agar tetap 1 baris tanpa scroll horizontal pada Bank Soal, Paket Tryout ([TryoutTable.jsx](frontend/src/components/TryoutTable.jsx)), dan Manajemen Latihan ([PracticeManagement.jsx](frontend/src/pages/PracticeManagement.jsx)).
- **Optimasi Load Dashboard Admin** ([useDashboard.js](frontend/src/hooks/useDashboard.js)): menghapus pemanggilan `getSystemStatus()` yang tidak terpakai saat membuka Dashboard Admin agar tidak memicu pengecekan jaringan provider AI berulang.

---

## [v04] - 2026-12-03 (Mode Demo Read-Only, Data Master, Optimasi Bank Soal & Metadata Kurikulum AI)

### Ditambahkan
- **Modul Latihan Siswa**: Alur latihan terpisah dari Tryout resmi (`t_practice`, `t_practice_question`, `t_practice_attempt`, `t_practice_answer`) untuk Admin, Guru, dan Siswa.
- **Mode Demo Read-Only (`DEMO_VIEWER`)**: Role demo terpusat (`backend/roles.py`, `frontend/src/constants/roles.js`), koneksi database read-only terpisah (`DEMO_DATABASE_URL`, `DEMO_SECRET_KEY`), middleware allowlist & penyamaran identitas/kunci jawaban (`backend/demo_access.py`), serta portal viewer (`/demo/:module`).
- **Menu Terpadu Data Master**: Menggabungkan menu *Kelola User*, *Mata Pelajaran*, *Data Siswa*, dan *Data Guru* untuk Admin menjadi satu halaman bertab (`/master`).
- **Pembaruan Skema Database di Pengaturan**: Modul migrasi berversi (`backend/db_migrations.py`, `v1–v3`), endpoint `GET/POST /api/settings/db-schema`, tab **Pembaruan Database** di Pengaturan Admin, dan banner peringatan otomatis di Dashboard Admin.
- **Metadata Kurikulum & Auto-Tag AI**: Katalog kurikulum tertutup (`backend/curriculum_catalog.py`), kolom `materi`, `sub_materi`, `fase`, `kelas` pada `t_question`, auto-tag non-blocking setelah simpan soal manual, klasifikasi batch soal lama (`✨ Klasifikasi Otomatis (AI)`), serta auto-tag langsung pada Generate Soal AI, Impor Dokumen, dan Impor Gambar.

### Diubah
- **Optimasi Bank Soal (PostgreSQL/Neon)**: `GET /api/questions` kini men-`defer` kolom `image_data` (`BYTEA`), menggunakan index relasi/filter, dan frontend beralih ke paginasi server-side dengan pencarian teks (*debounce* 300 ms) yang mencakup teks soal, mapel, materi, sub materi, fase, dan kelas.
- **Tampilan Tabel Bank Soal**: Baris soal diringkas menjadi 2 baris (teks soal + baris metadata `#id · Mapel · Tipe · Kelas · Sub Materi` sejajar dengan badge `Bergambar`, tanpa menampilkan label `Fase A/B/C`).

### Diperbaiki
- **Opsi PG Kompleks (`MULTIPLE_RESPONSE`)**: Memperbaiki inisialisasi kode opsi saat mengganti tipe soal manual ke PG Kompleks agar memakai kode numerik `1–4` sesuai validasi backend.

---

## [v03.1] - 2026-10-22 (Fitur Zoom Gambar Soal, Proteksi Database & Kebijakan Testing)

### Ditambahkan
- **Lightbox Zoom Gambar Soal saat Ujian**: Tombol `🔍 Perbesar` muncul di bawah gambar soal saat ujian berlangsung. Klik gambar atau tombol untuk membuka modal zoom fullscreen dengan kontrol `+` / `-` / `100%` dan tutup via tombol `×` atau tekan `ESC`. Blur backdrop dark glassmorphism.
- **Skrip Test Runner (`run_tests.ps1`)**: Script `backend/scripts/run_tests.ps1` untuk menjalankan unit test, menampilkan konfigurasi database dengan sensor sederhana, dan melaporkan status SUKSES/GAGAL. Runner yang ada saat ini membaca `.env`; skrip ini tidak mengisolasi atau memvalidasi database tes, sehingga tidak boleh dianggap aman untuk production.
- **Dukungan ENV_FILE di config.py**: `backend/config.py` mendukung environment variable `ENV_FILE` untuk memilih file `.env` alternatif. Runner tes tidak otomatis mengatur variabel ini.

### Diubah
- **Catatan kebijakan historis**: Pada saat entri ini ditulis, dokumen lama mengizinkan tes pada database production dengan cleanup. Kebijakan tersebut tidak aman dan sudah tidak berlaku; gunakan database tes terisolasi dan jangan arahkan tes ke production.
- **Tampilan Teks Soal (`white-space: pre-wrap`)**: Teks soal di halaman pengerjaan CBT, riwayat ujian, dan modal pratinjau kini mengikuti *line break* asli naskah soal (tidak kolaps menjadi satu paragraf padat).

### Diperbaiki
- **React Rules of Hooks di `ScoreReportModal.jsx`**: Pindahkan `useMemo` ke atas sebelum `if (!isOpen) return null` untuk menghindari pelanggaran Rules of Hooks.

---

## [v03] - 2026-10-21 (PostgreSQL, Concurrency & Optimasi Ujian)


### Ditambahkan
- **Dukungan PostgreSQL**: Backend mendukung PostgreSQL melalui SQLAlchemy dan mengaktifkan `pool_pre_ping` untuk memeriksa koneksi yang diambil dari pool. Kode engine saat ini tidak mengatur `pool_recycle`.
- **Proteksi Concurrency Ujian**: Menambahkan index unik parsial (`uq_attempt_active_per_student_tryout` pada `t_attempt(student_id, tryout_id)` dengan status `IN_PROGRESS`) untuk mencegah dua attempt aktif bersamaan akibat klik ganda atau multi-tab.
- **Scanner Soal Duplikat**: Fitur pendeteksi soal ganda/mirip (`GET /api/questions/find-duplicates`) dengan perbandingan teks soal dan pilihan jawaban serta tombol bulk delete.
- **Suite Pengujian Otomatis Pasca Update**: Tool verifikasi `scripts/run_post_update_checks.py` yang menguji integritas 13 tabel database, 25 endpoint API, dan seluruh 20 halaman frontend.
- **Code Splitting Frontend (React.lazy & Suspense)**: Mengurangi ukuran bundle utama frontend dari >600kB menjadi 301kB dengan lazy-loading halaman sekunder untuk mempercepat initial page load.
- **Notifikasi Instan Single-Session Kick**: Menangkap respons 401 dan detail alasan dari server untuk memicu toast notification yang jelas kepada pengguna ketika sesi dialihkan dari perangkat lain.
- **Optimasi Polling Notifikasi**: Menambahkan deteksi visibilitas tab (`document.visibilityState`) pada komponen Header sehingga polling HTTP otomatis dijeda saat tab diminimalkan atau tidak aktif, dan langsung diperbarui saat pengguna kembali.
- **Pencatatan Telemetri Anti-Cheat**: Menambahkan kolom `tab_switches_count` pada `t_attempt` untuk mencatat frekuensi siswa meninggalkan tab/jendela ujian secara real-time dan menampilkannya sebagai badge indikator integritas pada tabel Rekap Nilai Guru dan Admin.
- **Pratinjau Dokumen Rekap Nilai (View PDF) & Ekspor Excel/CSV**: Menambahkan modal pratinjau lembar rekapitulasi evaluasi siap cetak/simpan PDF A4 dengan kop resmi, ringkasan KPI (rata-rata, tertinggi, kelulusan, dan status anti-cheat), serta tombol ekspor langsung ke format CSV dan Microsoft Excel (.xls).
- **Panduan dan Kisi-Kisi Pembuatan Soal**: Menambahkan panduan konstruksi soal dan referensi indikator Kurikulum Merdeka melalui modal bertab, dengan pencarian materi serta filter fase.

### Diubah
- **Skema Keterangan Paket Tryout**: Atribut `difficulty` pada `t_tryout` dinaikkan limitasinya dari 20 karakter menjadi 150 karakter untuk membebaskan teks label paket ujian (misal: "Kelas Unggulan", "Tryout Akbar SNBT").
- **Standardisasi Opsi PGK / MCMA**: Kode pilihan ganda kompleks dinormalisasi menjadi numerik `1, 2, 3, 4` secara konsisten antara UI dan backend.

### Diperbaiki
- **Pembahasan AI (Ollama & Gemini)**: Memperbaiki kendala pemotongan (*truncation*) teks penjelasan AI pada soal Benar-Salah dan PGK dengan penggabungan chunks JSON robust (`strict=False`) dan cetakan instruksi 3 tahap.
- **Spasi Pembahasan**: Menghilangkan spasi/baris kosong berlebih (`\n\n`) dari output JSON AI secara otomatis.
- **Perbaikan Rute Admin Dashboard**: Memperbaiki `NameError: completed_attempts` pada endpoint `GET /api/admin/dashboard`.
- **Proteksi Integritas Riwayat Siswa**: Pada `delete_tryout` dan `bulk_delete_questions`, jika tryout/soal telah memiliki relasi riwayat pengerjaan siswa (`t_attempt` atau `t_answer`), sistem secara aman melakukan pengarsipan (`is_active = False`) untuk mencegah rusaknya foreign key atau hilangnya nilai siswa.
- **Modernisasi Python Datetime**: Mengganti pemanggilan `datetime.utcnow()` yang *deprecated* pada Python 3.12+ dengan helper `utc_now()`, menghilangkan seluruh *DeprecationWarning* dengan tetap mempertahankan kompatibilitas 100% pada kolom `TIMESTAMP WITHOUT TIME ZONE`.

---

## [v02] - 2026-10-15 (Media Soal, AI Vision & Keamanan Sesi)

### Ditambahkan
- **Dukungan Soal Bergambar (Image Support)**: Menambahkan kolom `image_data` (BYTEA) dan `image_mime_type` (VARCHAR 50) pada tabel `t_question`. Kompresi otomatis ke format WebP di sisi server.
- **Pembuatan Soal Otomatis & AI Vision**: Integrasi Ollama Vision dan Gemini Vision untuk ekstraksi soal dari dokumen PDF/Word dan cropping gambar.
- **Manajemen Pengaturan UI Dinamis (`t_app_setting`)**: Penyimpanan API key provider AI dan konfigurasi aktif dengan enkripsi simetris Fernet.
- **Single-Session Enforcement (Anti-Joki)**: Kolom `active_session_id` dan `active_session_expires_at` pada `t_user` untuk membatasi 1 akun hanya login di 1 perangkat pada satu waktu.
- **Label Dinamis Benar-Salah**: Kolom `true_label` dan `false_label` pada `t_question` (misal: "Sesuai / Tidak Sesuai", "Fakta / Opini").
- **Bobot Tipe Soal**: Kolom `weight_pg`, `weight_mcma`, dan `weight_bs` pada `t_tryout`.

---

## [v01] - 2026-10-01 (Fondasi CBT Dasar)

### Ditambahkan
- **Arsitektur Awal**: Framework FastAPI + React (Vite).
- **Sistem Autentikasi**: Autentikasi berbasis token JWT dengan role `ADMIN`, `GURU`, dan `SISWA`.
- **12 Tabel Relasional Inti**:
  - Pengguna & Profil: `t_user`, `t_student`, `t_teacher`.
  - Kurikulum & Soal: `t_subject`, `t_question`, `t_question_option`.
  - Paket Ujian: `t_tryout`, `t_tryout_question`.
  - Pengerjaan & Penilaian: `t_attempt`, `t_answer`, `t_result`.
  - Notifikasi: `t_notification`.
- **Manajemen Bank Soal & Paket Ujian**: Pembuatan soal pilihan ganda standar, penyusunan paket ujian dengan durasi menit dan batas waktu pengerjaan.
