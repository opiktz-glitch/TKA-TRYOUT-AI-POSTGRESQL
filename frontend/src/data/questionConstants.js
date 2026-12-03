// Konstanta yang dipakai bersama oleh halaman Bank Soal
// (QuestionManagement.jsx) dan komponen-komponen modalnya.

// Kode pilihan jawaban, urutannya = urutan tampil di form.
export const OPTION_CODES = ["A", "B", "C", "D"];
export const OPTION_CODES_MCMA = ["1", "2", "3", "4"];


// Tingkat kesulitan soal: value = yang dikirim/disimpan di backend,
// label = yang tampil di UI.
export const DIFFICULTIES = [
  {
    value: "EASY",
    label: "Mudah",
  },
  {
    value: "MEDIUM",
    label: "Sedang",
  },
  {
    value: "HARD",
    label: "Sulit",
  },
];

export const QUESTION_SOURCES = [
  {
    value: "MANUAL",
    label: "Manual",
    filterLabel: "Manual",
  },
  {
    value: "AI_GENERATED",
    label: "✨ AI",
    filterLabel: "Dibuat AI",
  },
  {
    value: "IMPORT_DOCUMENT",
    label: "📄 Dokumen",
    filterLabel: "Import Dokumen",
  },
  {
    value: "IMPORT_IMAGE",
    label: "🎯 Gambar",
    filterLabel: "Impor Gambar",
  },
];

export function getSourceLabel(source) {
  const found = QUESTION_SOURCES.find((item) => item.value === source);
  return found ? found.label : "Manual";
}
