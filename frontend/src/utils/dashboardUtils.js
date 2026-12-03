import { formatDate, parseUtcDate } from "./date";
import { ROLES } from "../constants/roles";



// =====================================================
// HELPER — potong teks panjang untuk preview singkat
// =====================================================

// =====================================================
// HELPER — nama tampilan provider AI untuk kartu "Status AI"
// milik GURU (GET /api/settings/ai-status cuma mengirim kode
// provider, mis. "OLLAMA", bukan label siap-tampil).
// =====================================================

export function providerLabel(activeProvider) {
  if (activeProvider === "OLLAMA") {
    return "Ollama";
  }

  if (activeProvider === "GEMINI") {
    return "Google Gemini";
  }

  return activeProvider || "-";
}

export function truncateText(text, maxLength = 70) {
  if (!text) {
    return "";
  }

  return text.length > maxLength
    ? `${text.slice(0, maxLength)}…`
    : text;
}


// =====================================================
// HELPER — format tanggal "dd/mm/yyyy" untuk label grafik
// Tren Nilai pada dashboard Siswa.
// =====================================================

export function shortDate(dateString) {
  const date = parseUtcDate(dateString);

  if (!date) {
    return "-";
  }

  return formatDate(date);
}


// =====================================================
// KOMPOSISI BANK SOAL (widget dashboard admin)
//
// Sel dengan jumlah soal di bawah batas ini diberi warna supaya
// admin langsung melihat "celah" bank soal. Ubah angkanya kalau
// dirasa terlalu ketat/longgar untuk skala soal Anda.
// =====================================================

export const MIN_QUESTIONS_PER_CELL = 5;


// =====================================================
// Jeda refresh angka "live" di dashboard admin (Sedang
// Mengerjakan, Selesai Hari Ini), dalam milidetik.
// =====================================================

export const LIVE_REFRESH_MS = 30000;

export function getBankBadgeClass(count) {
  if (count === 0) {
    return "score-badge is-fail";
  }

  if (count < MIN_QUESTIONS_PER_CELL) {
    return "score-badge is-incomplete";
  }

  return "score-badge is-pass";
}


// =====================================================
// PANEL "PERLU PERHATIAN" (dashboard admin)
// =====================================================

export function formatBytes(bytes) {
  if (!bytes) {
    return "0 KB";
  }

  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const ATTENTION_BADGE_BASE = {
  marginLeft: "auto",
  flexShrink: 0,
  padding: "3px 10px",
  borderRadius: 999,
  fontSize: 12,
  fontWeight: 600,
  whiteSpace: "nowrap",
};

// tone: "warn" (perlu dicek), "ok" (aman), "info" (netral)
export function attentionBadgeStyle(tone) {
  if (tone === "warn") {
    return { ...ATTENTION_BADGE_BASE, background: "#fff3cd", color: "#856404" };
  }

  if (tone === "ok") {
    return { ...ATTENTION_BADGE_BASE, background: "#d1e7dd", color: "#0f5132" };
  }

  return { ...ATTENTION_BADGE_BASE, background: "#f3f4f6", color: "#374151" };
}


// =====================================================
// TINGKAT NILAI (dashboard Siswa) -- dipakai bareng oleh
// kartu "Nilai per Mata Pelajaran" (badge + bar) dan kartu
// "Tren Nilai" (warna titik di grafik), supaya ambang batas
// hijau/kuning/merahnya konsisten di kedua tempat.
// =====================================================

export function scoreTier(score) {
  if (score >= 75) {
    return "is-pass";
  }

  if (score >= 60) {
    return "is-medium";
  }

  return "is-fail";
}


// =====================================================
// TITIK GRAFIK "TREN NILAI" (dashboard Siswa)
//
// Ubah daftar {score, ...} jadi koordinat SVG. Asumsi skala
// nilai 0-100 (sama seperti scoreTier() di atas dan bar di
// kartu "Nilai per Mata Pelajaran"). Nilai di-clamp ke 0-100
// supaya data yang di luar dugaan tidak menggambar titik di
// luar area grafik.
//
// Padding atas/bawah SENGAJA tidak simetris: atas perlu ruang
// lebih supaya angka nilai yang ditulis di atas tiap titik
// (lihat render-nya di JSX) tidak kepotong kalau nilainya
// mendekati 100, bawah cukup untuk sumbu tanggal.
// =====================================================

export const TREND_WIDTH = 320;
export const TREND_HEIGHT = 110;
export const TREND_PADDING_X = 20;
export const TREND_PADDING_TOP = 26;
export const TREND_PADDING_BOTTOM = 14;

// Garis bantu skala nilai (bukan cuma dekorasi kosong) --
// ditandai di 0/50/100 supaya posisi titik di grafik punya
// acuan angka, bukan cuma naik/turun relatif tanpa skala.
export const TREND_GRID_VALUES = [0, 50, 100];

export function trendValueToY(value) {
  const usableHeight = TREND_HEIGHT - TREND_PADDING_TOP - TREND_PADDING_BOTTOM;
  const clamped = Math.max(0, Math.min(100, value));

  return TREND_PADDING_TOP + usableHeight - (clamped / 100) * usableHeight;
}

export function buildTrendPoints(scores) {
  const n = scores.length;

  if (n === 0) {
    return [];
  }

  const usableWidth = TREND_WIDTH - TREND_PADDING_X * 2;

  return scores.map((score, i) => {
    const x =
      n === 1
        ? TREND_WIDTH / 2
        : TREND_PADDING_X + (i * usableWidth) / (n - 1);

    return { x, y: trendValueToY(score) };
  });
}


// =====================================================
// CACHE DASHBOARD — kunci cache per role
// (lihat services/dashboardCache.js)
// =====================================================

export function roleCacheKey(role) {
  if (role === ROLES.ADMIN) {
    return "admin";
  }

  if (role === ROLES.GURU) {
    return "teacher";
  }

  if (role === ROLES.SISWA) {
    return "student";
  }

  return null;
}
