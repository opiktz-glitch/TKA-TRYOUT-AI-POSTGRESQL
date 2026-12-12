import { useCallback, useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";
import { getTryoutLiveMonitor } from "../services/api";
import { IconRefresh } from "./Icons";
import Pagination from "./Pagination";
import { formatDateTime } from "../utils/date";
import "./TryoutLiveMonitorModal.css";

function formatRemaining(seconds) {
  if (seconds == null) return "-";
  if (seconds <= 0) return "Waktu habis";
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}m ${String(secs).padStart(2, "0")}d`;
}

export default function TryoutLiveMonitorModal({ tryoutId, title, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const ITEMS_PER_PAGE = 10;

  const fetchMonitor = useCallback(
    async ({ silent = false } = {}) => {
      try {
        if (silent) {
          setRefreshing(true);
        } else {
          setLoading(true);
        }
        const res = await getTryoutLiveMonitor(tryoutId);
        setData(res);
      } catch (err) {
        toast.error(err.message || "Gagal memuat monitor ujian");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [tryoutId]
  );

  useEffect(() => {
    if (!tryoutId) return undefined;
    let cancelled = false;
    async function loadInitial() {
      try {
        const res = await getTryoutLiveMonitor(tryoutId);
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) toast.error(err.message || "Gagal memuat monitor ujian");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadInitial();
    return () => {
      cancelled = true;
    };
  }, [tryoutId]);

  useEffect(() => {
    if (!tryoutId || !autoRefresh) return undefined;
    const timer = window.setInterval(() => {
      fetchMonitor({ silent: true });
    }, 15000);
    return () => window.clearInterval(timer);
  }, [tryoutId, autoRefresh, fetchMonitor]);

  const participants = useMemo(() => data?.participants || [], [data]);

  const filteredParticipants = useMemo(() => {
    const q = search.trim().toLowerCase();
    return participants.filter((row) => {
      if (statusFilter === "IN_PROGRESS" && row.status === "SUBMITTED") return false;
      if (statusFilter === "SUBMITTED" && row.status !== "SUBMITTED") return false;
      if (q && !(row.student_name || "").toLowerCase().includes(q)) return false;
      return true;
    });
  }, [participants, statusFilter, search]);

  const totalPages = Math.max(1, Math.ceil(filteredParticipants.length / ITEMS_PER_PAGE));
  const safeCurrentPage = Math.min(Math.max(1, currentPage), totalPages);
  const paginatedParticipants = filteredParticipants.slice(
    (safeCurrentPage - 1) * ITEMS_PER_PAGE,
    safeCurrentPage * ITEMS_PER_PAGE
  );

  return (
    <div className="modal-overlay">
      <div
        className="modal live-monitor-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="live-monitor-title"
      >
        <div className="modal-header">
          <div>
            <h2 id="live-monitor-title">Monitor Ujian Real-Time</h2>
            {title && <p>{title}</p>}
          </div>
          <button
            type="button"
            className="modal-close"
            aria-label="Tutup dialog"
            onClick={onClose}
          >
            ×
          </button>
        </div>

        <div className="modal-content">
          {loading ? (
            <div className="loading-message">Memuat status peserta tryout...</div>
          ) : (
            <>
              <div className="live-monitor-summary">
                <div className="live-monitor-stat">
                  <div className="live-monitor-stat-label">Sedang Mengerjakan</div>
                  <div className="live-monitor-stat-value">
                    {data?.in_progress_count ?? 0}
                  </div>
                </div>
                <div className="live-monitor-stat">
                  <div className="live-monitor-stat-label">Sudah Selesai</div>
                  <div className="live-monitor-stat-value">
                    {data?.submitted_count ?? 0}
                  </div>
                </div>
                <div className="live-monitor-stat">
                  <div className="live-monitor-stat-label">Total Percobaan</div>
                  <div className="live-monitor-stat-value">
                    {data?.total_attempts ?? 0}
                  </div>
                </div>
                <div className="live-monitor-stat">
                  <div className="live-monitor-stat-label">Jumlah Soal / Durasi</div>
                  <div className="live-monitor-stat-value">
                    {data?.total_questions ?? 0} / {data?.duration_minutes ?? 0}m
                  </div>
                </div>
              </div>

              <div className="live-monitor-toolbar">
                <div className="live-monitor-filters">
                  <input
                    type="text"
                    className="live-monitor-search"
                    placeholder="Cari nama peserta..."
                    aria-label="Cari nama peserta"
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setCurrentPage(1);
                    }}
                  />
                  <select
                    className="live-monitor-search"
                    style={{ minWidth: 160 }}
                    aria-label="Filter status peserta"
                    value={statusFilter}
                    onChange={(e) => {
                      setStatusFilter(e.target.value);
                      setCurrentPage(1);
                    }}
                  >
                    <option value="ALL">Semua Status</option>
                    <option value="IN_PROGRESS">Sedang Mengerjakan</option>
                    <option value="SUBMITTED">Sudah Selesai</option>
                  </select>
                </div>

                <div className="live-monitor-controls">
                  <label className="live-monitor-auto">
                    <input
                      type="checkbox"
                      checked={autoRefresh}
                      onChange={(e) => setAutoRefresh(e.target.checked)}
                    />
                    Auto-refresh 15 detik
                  </label>
                  <button
                    type="button"
                    className="secondary-button"
                    disabled={refreshing}
                    onClick={() => fetchMonitor({ silent: true })}
                  >
                    <IconRefresh size={15} /> {refreshing ? "Menyegarkan..." : "Segarkan"}
                  </button>
                </div>
              </div>

              <div className="live-monitor-table-wrap">
                <table className="score-table" style={{ minWidth: "100%", tableLayout: "auto" }}>
                  <thead>
                    <tr>
                      <th className="is-left">Nama Peserta</th>
                      <th>Status</th>
                      <th>Progres</th>
                      <th>Sisa Waktu / Selesai</th>
                      <th>Pindah Tab</th>
                      <th>Skor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {paginatedParticipants.map((row) => {
                      const isSubmitted = row.status === "SUBMITTED";
                      const tabCount = row.tab_switches_count ?? 0;
                      return (
                        <tr key={row.attempt_id}>
                          <td className="is-left is-nowrap">
                            <strong>{row.student_name}</strong>
                            <div className="score-secondary">
                              Mulai: {formatDateTime(row.started_at)}
                            </div>
                          </td>
                          <td className="is-center is-nowrap">
                            <span
                              className={`score-badge ${
                                isSubmitted ? "is-pass" : "is-progress"
                              }`}
                            >
                              {isSubmitted ? "Selesai" : "Mengerjakan"}
                            </span>
                          </td>
                          <td className="is-center is-nowrap">
                            <span className="score-value">
                              {row.answered_count}/{row.total_questions}
                            </span>
                          </td>
                          <td className="is-center is-nowrap">
                            {isSubmitted
                              ? formatDateTime(row.finished_at)
                              : formatRemaining(row.remaining_seconds)}
                          </td>
                          <td className="is-center is-nowrap">
                            {tabCount > 0 ? (
                              <span className="score-badge is-warning">
                                {tabCount}x
                              </span>
                            ) : (
                              "0x"
                            )}
                          </td>
                          <td className="is-center is-nowrap">
                            {isSubmitted && row.score != null ? (
                              <strong>{row.score}</strong>
                            ) : (
                              "-"
                            )}
                          </td>
                        </tr>
                      );
                    })}
                    {filteredParticipants.length === 0 && (
                      <tr>
                        <td colSpan="6" className="empty-message">
                          {participants.length === 0
                            ? "Belum ada peserta yang memulai tryout ini."
                            : "Tidak ada peserta yang cocok dengan filter."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="live-monitor-meta">
                <span>
                  Terakhir diperbarui:{" "}
                  {data?.checked_at ? formatDateTime(data.checked_at) : "-"}
                </span>
                {filteredParticipants.length > 0 && (
                  <Pagination
                    currentPage={safeCurrentPage}
                    totalPages={totalPages}
                    totalItems={filteredParticipants.length}
                    pageSize={ITEMS_PER_PAGE}
                    itemLabel="peserta"
                    onPageChange={setCurrentPage}
                  />
                )}
              </div>
            </>
          )}
        </div>

        <div className="modal-footer">
          <button type="button" className="secondary-button" onClick={onClose}>
            Tutup
          </button>
        </div>
      </div>
    </div>
  );
}
