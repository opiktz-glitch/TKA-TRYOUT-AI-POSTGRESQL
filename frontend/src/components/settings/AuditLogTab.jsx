import { useCallback, useEffect, useState } from "react";
import { getAdminAuditLogs } from "../../services/api";
import { IconHistory, IconRefresh } from "../Icons";
import Pagination from "../Pagination";
import { formatDateTime } from "../../utils/date";
import "../ScoreTable.css";

const ACTION_OPTIONS = [
  { value: "", label: "Semua Aktivitas" },
  { value: "TRYOUT_CREATE", label: "Buat Tryout" },
  { value: "TRYOUT_UPDATE", label: "Edit Tryout" },
  { value: "TRYOUT_DELETE", label: "Hapus Tryout" },
  { value: "QUESTION_BULK_DELETE", label: "Hapus Massal Soal" },
  { value: "AI_CONFIG_UPDATE", label: "Ubah Konfigurasi AI" },
  { value: "SECRET_KEY_UPDATE", label: "Ubah SECRET_KEY" },
  { value: "SECRET_KEY_ROTATE", label: "Rotasi SECRET_KEY" },
  { value: "POSTGRES_BACKUP_CREATE", label: "Buat Backup DB" },
  { value: "POSTGRES_RESTORE", label: "Restore DB" },
  { value: "DB_SCHEMA_UPDATE", label: "Pembaruan Skema DB" },
];

export default function AuditLogTab() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [actionFilter, setActionFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const LIMIT = 15;

  const loadLogs = useCallback(async (targetPage, targetAction, targetSearch) => {
    try {
      setLoading(true);
      setError("");
      const data = await getAdminAuditLogs({
        page: targetPage,
        limit: LIMIT,
        action: targetAction,
        search: targetSearch.trim(),
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
    } catch (err) {
      setError(err.message || "Gagal memuat log aktivitas.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function fetchInitial() {
      try {
        setLoading(true);
        setError("");
        const data = await getAdminAuditLogs({
          page,
          limit: LIMIT,
          action: actionFilter,
          search: search.trim(),
        });
        if (cancelled) return;
        setItems(data.items || []);
        setTotal(data.total || 0);
        setTotalPages(data.total_pages || 1);
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Gagal memuat log aktivitas.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchInitial();
    return () => {
      cancelled = true;
    };
  }, [page, actionFilter, search]);

  return (
    <div className="dashboard-card settings-card">
      <h2>
        <IconHistory size={18} /> Log Aktivitas Admin &amp; Guru
      </h2>
      <p className="settings-desc">
        Catatan aksi sensitif pada tryout, bank soal, konfigurasi AI, keamanan, dan database.
      </p>

      <div className="score-toolbar" style={{ marginBottom: 14 }}>
        <input
          type="text"
          className="score-select"
          style={{ flex: 1, minWidth: 200 }}
          placeholder="Cari username, aksi, atau detail..."
          aria-label="Cari log aktivitas"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        <select
          className="score-select"
          aria-label="Filter jenis aktivitas"
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
        >
          {ACTION_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="secondary-button"
          disabled={loading}
          onClick={() => loadLogs(page, actionFilter, search)}
        >
          <IconRefresh size={15} /> Segarkan
        </button>
      </div>

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="settings-loading">Memuat log aktivitas...</div>
      ) : items.length === 0 ? (
        <div className="empty-message">Belum ada catatan aktivitas yang sesuai.</div>
      ) : (
        <>
          <div className="table-container">
            <table className="score-table is-compact">
              <thead>
                <tr>
                  <th className="is-left">Waktu</th>
                  <th className="is-left">Pelaku</th>
                  <th className="is-left">Aksi</th>
                  <th className="is-left">Detail</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="is-nowrap">{formatDateTime(item.created_at)}</td>
                    <td className="is-nowrap">
                      <strong>{item.actor_username}</strong>{" "}
                      <span className="settings-muted">({item.actor_role})</span>
                    </td>
                    <td className="is-nowrap">
                      <span className="score-badge is-attempt">{item.action}</span>
                    </td>
                    <td>{item.detail || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Pagination
            currentPage={page}
            totalPages={totalPages}
            totalItems={total}
            pageSize={LIMIT}
            itemLabel="log"
            onPageChange={setPage}
          />
        </>
      )}
    </div>
  );
}
