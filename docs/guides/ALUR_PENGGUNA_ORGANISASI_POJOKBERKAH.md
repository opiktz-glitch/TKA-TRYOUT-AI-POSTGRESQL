# Alur Pengguna Organisasi (Sekolah / Komunitas) pada Tryout TKA

Dokumen ini menjelaskan alur lengkap **organisasi** (sekolah atau komunitas) di aplikasi **Tryout TKA** (`https://tryout.pojokberkah.online/`): mulai dari mendaftarkan organisasi, mengelola anggota, membuat atau mengambil soal, hingga membuat Latihan dan Tryout.

> **Status Implementasi:** Alur ini mengacu pada [RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md](../plans/RENCANA_MULTI_TENANT_UMUM_DAN_SEKOLAH.md) (Bagian 5, 6.3, 6.7, 7) dan [INTEGRASI_POJOKBERKAH.md](../plans/INTEGRASI_POJOKBERKAH.md). Fitur pendaftaran organisasi, undangan, kelas, dan berbagi konten akan aktif setelah fase Multi-Tenant diimplementasikan. Saat ini yang sudah berjalan di aplikasi: pembuatan soal sendiri (manual/AI/dokumen/gambar), Latihan, Tryout (termasuk jadwal, PIN, dan Monitor Real-Time), Analisis Butir Soal, serta Audit Log untuk satu sekolah.

Panduan untuk pengguna umum (peserta perorangan) ada di [ALUR_PENGGUNA_UMUM_POJOKBERKAH.md](ALUR_PENGGUNA_UMUM_POJOKBERKAH.md).

---

## Peran dalam Organisasi

| Peran | Cara Mendapatkannya | Fokus Tugas |
|---|---|---|
| **Admin Organisasi** | Otomatis dari pengajuan organisasi yang disetujui; tambahan admin hanya lewat pengangkatan oleh admin yang ada | Mengelola organisasi, anggota, kelas, undangan, kode gabung, dan melihat seluruh rekap |
| **Guru** | Dibuat admin, diundang lewat email khusus guru, atau diangkat dari anggota (email wajib terverifikasi) | Membuat/mengambil soal, membuat Latihan & Tryout, menyetujui anggota, melihat nilai kelasnya |
| **Siswa Organisasi** | Gabung lewat kode gabung, tautan undangan, atau dibuat/diimpor admin | Mengerjakan paket yang ditugaskan dan paket `PUBLIC` (jika diizinkan organisasi) |

> Guru **tidak dapat mendaftar sendiri**. Admin terakhir sebuah organisasi tidak boleh diturunkan, dihapus, atau keluar.

---

## 1. Mendaftarkan Organisasi

```mermaid
flowchart TD
    A["Pemohon daftar akun umum & verifikasi email"] --> B["Buka /daftar-organisasi"]
    B --> C["Isi form pengajuan + Turnstile"]
    C --> D["Status PENDING (bisa diedit/dibatalkan)"]
    D --> E["Super Admin meninjau (target 1-3 hari)"]
    E -- Disetujui --> F["Organisasi dibuat, pemohon menjadi Admin Organisasi"]
    E -- Ditolak --> G["Email berisi alasan, boleh ajukan lagi setelah 7 hari"]
```

1. **Daftar akun umum** di `https://tryout.pojokberkah.online/register` dan **verifikasi email** (pemohon harus berada di organisasi Platform; bila sudah di organisasi lain, keluar dulu).
2. Buka **`/daftar-organisasi`** (dari menu profil, halaman login, atau katalog publik; dari situs Pojok Berkah lewat tombol *Daftarkan sekolah/komunitas Anda*).
3. Isi form: **nama organisasi, jenis (sekolah/komunitas), kota, nomor WhatsApp, tujuan, perkiraan jumlah anggota**, lalu selesaikan Turnstile. Sistem memberi peringatan bila nama mirip organisasi yang sudah ada.
4. Pengajuan tersimpan dengan status **`PENDING`**. Pemohon dapat melihat **Status Pengajuan**, mengedit, atau membatalkannya selama masih `PENDING`.
5. **Super Admin** menerima pemberitahuan (antrean *Pengajuan Organisasi*, email, dan opsional Telegram/WhatsApp), meninjau, lalu **setujui** atau **tolak** (alasan wajib bila ditolak).
6. Saat **disetujui**, sistem dalam satu transaksi:
   - membuat organisasi (`join_policy = APPROVAL`, **kode gabung otomatis**, `allow_public_content = TRUE`, `allow_content_sharing = FALSE`, kuota AI harian awal),
   - memindahkan pemohon ke organisasi tersebut sebagai **Admin Organisasi**,
   - mencatat audit log dan mengirim email hasil.

---

## 2. Mendaftarkan Anggota

### 2.1 Siswa

| Jalur | Cara Kerja |
|---|---|
| **Kode gabung** | Siswa mendaftar akun umum lalu memasukkan kode gabung di profil (`POST /api/student/join-organization`). `APPROVAL` (default): menunggu persetujuan admin/guru. `AUTO`: langsung masuk. `CLOSED`: ditolak. |
| **Tautan undangan** | Admin membuat tautan berbatas waktu dan jumlah pakai (bisa menetapkan kelas). Siswa yang membuka tautan langsung disetujui. |
| **Dibuat / diimpor admin** | Satu per satu atau **impor CSV/Excel** (nama, username/email, kelas). Sandi awal dibuat otomatis, dapat diunduh sekali, dan siswa wajib ganti sandi saat login pertama. Siswa tanpa email tidak diwajibkan verifikasi. |

Aturan penting:
- Satu permintaan `PENDING` per pengguna.
- Siswa yang sudah di organisasi lain harus **keluar dulu** sebelum mengajukan gabung baru.
- Percobaan kode gabung dibatasi (rate-limit per IP dan akun) dengan pesan galat seragam.
- Admin dapat **mengganti (rotate) kode gabung** kapan saja jika bocor.

### 2.2 Guru

| Jalur | Cara Kerja |
|---|---|
| **Dibuat Admin Organisasi** | Admin mengisi nama + email + sandi awal; email wajib diverifikasi lewat tautan. |
| **Undangan khusus guru** | Admin membuat undangan `GURU` terikat `invited_email` (sekali pakai, kedaluwarsa). Calon guru login/daftar dengan **email yang sama** dan langsung menjadi guru. |
| **Diangkat dari anggota** | Admin mengubah peran anggota `SISWA` ber-email terverifikasi menjadi `GURU`. |
| **Impor CSV guru** | Kolom email wajib; sistem mengirim undangan, bukan sandi. |

### 2.3 Menyetujui Permintaan Gabung
Admin atau Guru membuka daftar **Permintaan Gabung** (`GET /api/org/join-requests`), lalu **menyetujui atau menolak** (`approve` / `reject`). Pemohon mendapat pemberitahuan.

---

## 3. Mengelola Kelas

1. Admin/Guru membuat **kelas** (nama, tahun ajaran).
2. Menambahkan siswa ke kelas (manual, impor, atau otomatis lewat tautan undangan berkelas).
3. Menetapkan guru pengampu per kelas.
4. Menugaskan paket Tryout/Latihan ke kelas lengkap dengan jadwal dan batas percobaan (`POST /api/tryouts/{id}/assign`).

---

## 4. Menyiapkan Soal: Buat Sendiri atau Ambil yang Sudah Ada

```mermaid
flowchart LR
    A["Bank Soal Organisasi"] --> B["Buat sendiri"]
    A --> C["Ambil soal yang sudah ada"]
    B --> B1["Manual"]
    B --> B2["Generate AI"]
    B --> B3["Impor Dokumen"]
    B --> B4["Impor Gambar"]
    C --> C1["Clone paket/soal PUBLIC"]
    C --> C2["Clone paket/soal SHARED dari organisasi lain"]
    C --> C3["Pakai langsung paket PUBLIC untuk siswa"]
```

### 4.1 Membuat Soal Sendiri
Di menu **Bank Soal** (Admin dan Guru), soal bisa dibuat lewat:
- **Manual**: pilihan ganda, PG kompleks, dan Benar/Salah, lengkap dengan pembahasan, gambar, serta metadata kurikulum (mapel, materi, sub materi, fase, kelas).
- **Generate AI**: memakai konfigurasi AI aktif, dibatasi **kuota AI harian organisasi** (`429` bila terlampaui); hanya untuk Guru/Admin.
- **Impor dokumen** (Word/PDF) dan **impor gambar** (soal bergambar).

Soal yang dibuat otomatis berstatus **`PRIVATE`** (hanya terlihat di organisasi sendiri).

### 4.2 Mengambil Soal/Paket yang Sudah Ada
| Sumber | Cara Pakai |
|---|---|
| **Katalog `PUBLIC`** (`GET /api/catalog`) | Guru/Admin dapat **clone** paket atau soal ke bank soal organisasinya (`POST .../clone`); salinan menjadi milik organisasi dan bisa disunting bebas. Jejak sumber asli tersimpan (`source_content_id`, `source_org_id`). |
| **Konten `SHARED`** dari organisasi lain | Pemilik membagikan ke organisasi tertentu atau lewat tautan berbatas waktu; penerima dapat melakukan clone. |
| **Mengerjakan langsung** | Paket `PUBLIC` bisa langsung dikerjakan siswa organisasi bila `allow_public_content` aktif, tanpa perlu clone. |

### 4.3 Mempublikasikan Soal/Paket ke Publik
- Guru/Admin dapat **mengajukan paket ke `PUBLIC`** (`submit-public`) bila organisasi mengaktifkan `allow_content_sharing`.
- **Super Admin** memoderasi (setujui/tolak dengan alasan); pengaju mendapat pemberitahuan.
- Nilai `PUBLIC` hanya bisa diberikan melalui moderasi (atau langsung oleh Super Admin).

---

## 5. Membuat Latihan (Latihan Mandiri)

1. Buka menu **Latihan** (Admin/Guru) → **Tambah Latihan**.
2. Pilih mata pelajaran dan **pilih soal dari bank soal organisasi** (hasil buat sendiri maupun hasil clone).
3. Atur opsi **acak urutan soal** dan **acak pilihan jawaban**.
4. Simpan sebagai `DRAFT`, tinjau, lalu **terbitkan** (`PUBLISHED`).
5. Siswa organisasi dapat mengerjakan berulang kali, melihat **kunci jawaban dan pembahasan setelah menjawab**, lalu memakai **Latihan Ulang Soal Salah** dan **Bookmark**.
6. Latihan yang tidak lagi dipakai dapat **diarsipkan** (ikon arsip), bukan dihapus.

> Latihan terpisah dari Tryout dan nilai resmi. Kunci jawaban tidak dikirim sebelum siswa menjawab.

---

## 6. Membuat Tryout

1. Buka menu **Paket Tryout** → **Tambah Tryout**.
2. **Langkah 1 — Informasi:** judul, mata pelajaran, kelas, durasi, nilai maksimal, bobot penilaian (PG / PG Kompleks / Benar-Salah = 100%), keterangan, serta **jadwal buka–tutup** dan **PIN/Token akses** (opsional).
3. **Langkah 2 — Pilih Soal:** pilih dari bank soal organisasi (dengan filter, pencarian, dan **pilih acak dengan preset**), atur nomor dan poin tiap soal.
4. **Simpan & aktifkan** paket, lalu **tugaskan ke kelas** (jadwal dan batas percobaan).
5. **Selama ujian berlangsung**, guru memakai **Monitor Ujian Real-Time** (status peserta, progres jawaban, sisa waktu, jumlah pindah tab).
6. **Setelah ujian**, tersedia **Papan Peringkat** (terisolasi per organisasi), **Rekap Nilai**, **Laporan & Analisis**, dan **Analisis Butir Soal** (tingkat kesulitan empiris dan distribusi pengecoh).

---

## 7. Laporan, Pemantauan, dan Pengamanan

| Kebutuhan | Fitur |
|---|---|
| Rekap nilai dan laporan | Admin melihat seluruh organisasi; Guru melihat paket/kelas miliknya |
| Evaluasi kualitas soal | Analisis Butir Soal (dari Laporan atau Paket Tryout) |
| Pengawasan ujian | Monitor Real-Time, jadwal & PIN, indikator pindah tab |
| Jejak aktivitas | Audit Log (perubahan peran, persetujuan gabung, penghapusan, rotasi kode, impor massal, moderasi) |
| Reset sandi anggota | Admin/guru mereset password siswa organisasi (`must_change_password`) |
| Kuota AI | Dibatasi per organisasi per hari; diatur oleh Super Admin |
| Isolasi data | Data siswa dan nilai tidak pernah terlihat lintas organisasi |

---

## 8. Ringkasan Alur dari Awal sampai Siswa Mengerjakan

```mermaid
flowchart TD
    A["Daftar akun umum & verifikasi email"] --> B["Ajukan organisasi di /daftar-organisasi"]
    B --> C["Super Admin setujui -> pemohon jadi Admin Organisasi"]
    C --> D["Admin: undang/angkat guru, bagikan kode gabung atau impor siswa"]
    D --> E["Siswa gabung -> admin/guru setujui permintaan"]
    E --> F["Guru: buat kelas & masukkan siswa"]
    F --> G["Guru: buat soal sendiri atau clone dari katalog PUBLIC/SHARED"]
    G --> H["Guru: buat Latihan dan/atau Tryout, tugaskan ke kelas"]
    H --> I["Siswa mengerjakan, guru memantau real-time"]
    I --> J["Rekap nilai, analisis butir soal, dan evaluasi"]
```
