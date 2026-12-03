import { useState, useEffect } from "react";
import { useAuth } from "../auth/AuthContext";
import { getAdminReportOverview } from "../services/api";
import { readPageCache, writePageCache } from "../services/pageCache";
import { downloadCsv, printReport } from "../utils/report";
import { formatDate } from "../utils/date";
import toast from "react-hot-toast";

const REPORT_CACHE_KEY = "admin-report";

const INITIAL_FILTERS = {
  startDate: "",
  endDate: "",
  subjectId: "",
  kelas: "",
};

export function useAdminReport() {
  const { user } = useAuth();

  const cachedReport = readPageCache(user?.id, REPORT_CACHE_KEY);

  const [report, setReport] = useState(() => cachedReport ?? null);
  const [loading, setLoading] = useState(() => !cachedReport);
  const [filtering, setFiltering] = useState(false);
  const [filters, setFilters] = useState(INITIAL_FILTERS);

  const hasActiveFilters = Boolean(
    filters.startDate || filters.endDate || filters.subjectId || filters.kelas
  );

  useEffect(() => {
    loadReport(filters);
  }, [filters.startDate, filters.endDate, filters.subjectId, filters.kelas]);

  async function loadReport(activeFilters) {
    const isUnfiltered =
      !activeFilters.startDate &&
      !activeFilters.endDate &&
      !activeFilters.subjectId &&
      !activeFilters.kelas;
    const hasCachedReport =
      isUnfiltered && Boolean(readPageCache(user?.id, REPORT_CACHE_KEY));

    try {
      if (!hasCachedReport && !report) {
        setLoading(true);
      } else {
        setFiltering(true);
      }

      const data = await getAdminReportOverview(activeFilters);

      setReport(data);
      if (isUnfiltered) {
        writePageCache(user?.id, REPORT_CACHE_KEY, data);
      }
    } catch (err) {
      console.error("LOAD ADMIN REPORT ERROR:", err);
      toast.error(err.message || "Gagal memuat laporan", {
        id: "load-admin-report",
      });
    } finally {
      setLoading(false);
      setFiltering(false);
    }
  }

  function updateFilter(field, value) {
    setFilters((prev) => ({ ...prev, [field]: value }));
  }

  function resetFilters() {
    setFilters(INITIAL_FILTERS);
  }

  function exportCsv() {
    if (!report) {
      return;
    }

    const rows = [
      ["Laporan Analitik Admin"],
      [
        "Periode",
        filters.startDate || filters.endDate
          ? `${filters.startDate ? formatDate(filters.startDate) : "Awal"} s.d. ${filters.endDate ? formatDate(filters.endDate) : "Sekarang"}`
          : "Semua Waktu",
      ],
      ["Kelas", filters.kelas || "Semua Kelas"],
      [],
      ["RINGKASAN TRYOUT"],
      ["Total Siswa", report.total_students],
      ["Total Guru", report.total_teachers],
      ["Total Paket Tryout", report.total_tryouts],
      ["Total Attempt Selesai", report.total_attempts],
      [
        "Rata-rata Persentase Skor",
        report.average_percentage_overall !== null &&
        report.average_percentage_overall !== undefined
          ? `${report.average_percentage_overall}%`
          : "-",
      ],
      [],
      ["PENGUASAAN PER MATERI & SUB MATERI"],
      ["Mata Pelajaran", "Kelas", "Materi", "Sub Materi", "Dijawab", "Benar", "Akurasi (%)"],
      ...(report.topic_mastery || []).map((t) => [
        t.subject_name,
        t.kelas,
        t.materi,
        t.sub_materi,
        t.total_answered,
        t.correct_count,
        `${t.accuracy_percentage}%`,
      ]),
      [],
      ["RATA-RATA PER MATA PELAJARAN"],
      ["Mata Pelajaran", "Rata-rata (%)", "Jumlah Percobaan"],
      ...(report.average_score_per_subject || []).map((s) => [
        s.subject_name,
        `${subjectPercentage(s)}%`,
        s.total_attempts,
      ]),
      [],
      ["SOAL PALING SERING SALAH"],
      ["Mata Pelajaran", "Kelas", "Sub Materi", "Soal", "Dijawab", "Salah (%)"],
      ...(report.hardest_questions || []).map((q) => [
        q.subject_name,
        q.kelas || "-",
        q.sub_materi || "-",
        q.question_text,
        q.total_answered,
        `${q.wrong_percentage}%`,
      ]),
      [],
      ["AKTIVITAS LATIHAN MANDIRI (TERPISAH DARI TRYOUT)"],
      ["Latihan Diterbitkan", report.practice_summary?.published_count ?? 0],
      ["Sesi Latihan Selesai", report.practice_summary?.completed_attempts ?? 0],
    ];

    downloadCsv(`laporan-admin-${formatDate(new Date()).replaceAll("/", "-")}.csv`, rows);
  }

  // Rata-rata per mapel dalam PERSEN dari skor maksimal tiap tryout
  function subjectPercentage(subject) {
    return subject.average_percentage ?? subject.average_score;
  }

  const overallPercentage =
    report?.average_percentage_overall ?? report?.average_score_overall ?? null;

  function scoreBarWidth(percentage) {
    return Math.min(100, Math.max(0, percentage));
  }

  const maxTrendCount = report
    ? Math.max(1, ...report.attempts_trend.map((d) => d.count))
    : 1;

  const trendDays = report ? report.attempts_trend.length : 0;

  const trendTotal = report
    ? report.attempts_trend.reduce((sum, d) => sum + d.count, 0)
    : 0;

  const busiestDay = report
    ? report.attempts_trend.reduce(
        (best, d) => (d.count > (best?.count ?? 0) ? d : best),
        null
      )
    : null;

  return {
    report,
    loading,
    filtering,
    filters,
    hasActiveFilters,
    updateFilter,
    resetFilters,
    exportCsv,
    printReport,
    overallPercentage,
    subjectPercentage,
    scoreBarWidth,
    maxTrendCount,
    trendDays,
    trendTotal,
    busiestDay,
  };
}
