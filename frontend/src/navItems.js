// =========================================================
// DAFTAR MENU (untuk quick-nav search di Header)
//
// SENGAJA daftar terpisah, bukan dibaca otomatis dari Sidebar.jsx
// -- link Sidebar ditulis manual per role di sana (bukan di-generate
// dari data), jadi daftar ini disalin manual dan HARUS diperbarui
// bareng kalau Sidebar.jsx berubah (menu ditambah/dihapus/pindah
// role). Ini murni untuk lompat cepat ke halaman lewat pencarian,
// TIDAK mencari isi/data di database sama sekali.
// =========================================================

import { ROLES } from "./constants/roles";

export const NAV_ITEMS = [
  { path: "/dashboard", label: "Dashboard", roles: [ROLES.ADMIN, ROLES.GURU, ROLES.SISWA] },

  // ADMIN
  { path: "/master", label: "Data Master", roles: [ROLES.ADMIN] },
  { path: "/master?tab=users", label: "Kelola User", roles: [ROLES.ADMIN] },
  { path: "/master?tab=subjects", label: "Mata Pelajaran", roles: [ROLES.ADMIN] },
  { path: "/master?tab=students", label: "Data Siswa", roles: [ROLES.ADMIN] },
  { path: "/master?tab=teachers", label: "Data Guru", roles: [ROLES.ADMIN] },
  { path: "/subjects", label: "Mata Pelajaran", roles: [ROLES.GURU] },
  { path: "/questions", label: "Bank Soal", roles: [ROLES.ADMIN, ROLES.GURU] },
  { path: "/tryouts", label: "Paket Tryout", roles: [ROLES.ADMIN, ROLES.GURU] },
  { path: "/practices", label: "Latihan Siswa", roles: [ROLES.ADMIN, ROLES.GURU] },
  { path: "/admin/scores", label: "Nilai", roles: [ROLES.ADMIN] },
  { path: "/admin/reports", label: "Laporan", roles: [ROLES.ADMIN] },
  { path: "/admin/settings", label: "Pengaturan", roles: [ROLES.ADMIN] },

  // GURU
  { path: "/teacher/students", label: "Peserta", roles: [ROLES.GURU] },
  { path: "/teacher/scores", label: "Nilai", roles: [ROLES.GURU] },
  { path: "/teacher/reports", label: "Laporan", roles: [ROLES.GURU] },

  // SISWA
  { path: "/student/tryouts", label: "Daftar Tryout", roles: [ROLES.SISWA] },
  { path: "/student/practices", label: "Latihan", roles: [ROLES.SISWA] },
  { path: "/student/history", label: "Riwayat & Hasil", roles: [ROLES.SISWA] },
  { path: "/student/profile", label: "Profil", roles: [ROLES.SISWA] },

  // DEMO VIEWER
  { path: "/demo/dashboard", label: "Dashboard Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/questions", label: "Bank Soal Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/tryouts", label: "Paket Tryout Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/students", label: "Data Siswa Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/teachers", label: "Data Guru Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/scores", label: "Nilai Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/reports", label: "Laporan Demo", roles: [ROLES.DEMO_VIEWER] },
  { path: "/demo/practices", label: "Latihan Demo", roles: [ROLES.DEMO_VIEWER] },
];
