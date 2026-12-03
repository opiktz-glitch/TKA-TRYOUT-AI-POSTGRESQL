import { useEffect, useMemo, useState } from "react";
import { getQuestionCoverageSummary } from "../services/api";

function QuestionCoverageModal({
  subjects = [],
  initialSubjectId = "",
  onlyMine = false,
  onClose,
  onCreateAiForTopic,
}) {
  const defaultSubjectId = useMemo(() => {
    if (initialSubjectId) {
      return String(initialSubjectId);
    }
    return subjects.length > 0 ? String(subjects[0].id) : "";
  }, [initialSubjectId, subjects]);

  const [subjectId, setSubjectId] = useState(defaultSubjectId);
  const [statusFilter, setStatusFilter] = useState("all");
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!subjectId) {
      return;
    }
    let cancelled = false;
    async function loadSummary() {
      try {
        setLoading(true);
        setError("");
        const data = await getQuestionCoverageSummary({
          subjectId,
          onlyMine,
        });
        if (!cancelled) {
          setSummary(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Gagal memuat ringkasan cakupan materi");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }
    loadSummary();
    return () => {
      cancelled = true;
    };
  }, [subjectId, onlyMine]);

  const filteredCatalogItems = useMemo(() => {
    const items = summary?.catalog_items || [];
    if (statusFilter === "missing") {
      return items.filter((item) => item.total_questions === 0);
    }
    if (statusFilter === "low") {
      return items.filter(
        (item) => item.total_questions > 0 && item.total_questions < 5
      );
    }
    if (statusFilter === "enough") {
      return items.filter((item) => item.total_questions >= 5);
    }
    return items;
  }, [summary, statusFilter]);

  function handleCreateClick(item) {
    if (!onCreateAiForTopic) {
      return;
    }
    const extraParts = [
      item.sub_materi && item.sub_materi !== "-"
        ? `Sub Materi: ${item.sub_materi}`
        : null,
      item.fase ? `Fase: ${item.fase}` : null,
      item.kelas ? `Kelas: ${item.kelas}` : null,
    ].filter(Boolean);

    onCreateAiForTopic({
      subject_id: subjectId,
      materi: item.materi,
      difficulty: "MEDIUM",
      additional_instruction: extraParts.join(", "),
    });
    onClose();
  }

  return (
    <div
      className="modal-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="question-coverage-title"
    >
      <div className="modal" style={{ maxWidth: 940, width: "95%" }}>
        <div className="modal-header">
          <div>
            <h2 id="question-coverage-title">Ringkasan &amp; Cakupan Materi</h2>
            <p>
              Lihat jumlah soal per klasifikasi kisi-kisi serta materi yang belum memiliki soal.
            </p>
          </div>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            aria-label="Tutup modal cakupan materi"
          >
            ✕
          </button>
        </div>

        <div className="modal-content">
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: 12,
              marginBottom: 14,
              alignItems: "end",
            }}
          >
            <div className="form-group" style={{ marginBottom: 0, minWidth: 230 }}>
              <label htmlFor="coverage-subject">Mata Pelajaran</label>
              <select
                id="coverage-subject"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                disabled={loading || subjects.length === 0}
              >
                {subjects.length === 0 && <option value="">Belum ada mapel</option>}
                {subjects.map((subj) => (
                  <option key={subj.id} value={subj.id}>
                    {subj.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group" style={{ marginBottom: 0, minWidth: 210 }}>
              <label htmlFor="coverage-status-filter">Filter Status Kisi-Kisi</label>
              <select
                id="coverage-status-filter"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                disabled={loading || !summary?.has_catalog}
              >
                <option value="all">Semua Topik</option>
                <option value="missing">Belum Ada Soal (0)</option>
                <option value="low">Perlu Tambahan (1–4 soal)</option>
                <option value="enough">Sudah Cukup (≥ 5 soal)</option>
              </select>
            </div>
          </div>

          {loading && (
            <div className="loading-message">Memuat ringkasan cakupan soal...</div>
          )}

          {error && <div className="error-message">{error}</div>}

          {!loading && !error && summary && (
            <>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
                  gap: 10,
                  marginBottom: 14,
                }}
              >
                <div
                  style={{
                    padding: "10px 12px",
                    borderRadius: 8,
                    border: "1px solid var(--line, #e5e7eb)",
                    background: "var(--bg-soft, #f8fafc)",
                  }}
                >
                  <div style={{ fontSize: 12, color: "#6b7280" }}>Total Soal Aktif</div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: "var(--accent-hover)" }}>
                    {summary.total_questions}
                  </div>
                </div>

                {summary.has_catalog && (
                  <>
                    <div
                      style={{
                        padding: "10px 12px",
                        borderRadius: 8,
                        border: "1px solid var(--line, #e5e7eb)",
                        background: "var(--bg-soft, #f8fafc)",
                      }}
                    >
                      <div style={{ fontSize: 12, color: "#6b7280" }}>Topik Terisi</div>
                      <div style={{ fontSize: 20, fontWeight: 700, color: "#059669" }}>
                        {summary.catalog_covered_topics} / {summary.catalog_total_topics}
                      </div>
                    </div>

                    <div
                      style={{
                        padding: "10px 12px",
                        borderRadius: 8,
                        border: "1px solid var(--line, #e5e7eb)",
                        background: "var(--bg-soft, #f8fafc)",
                      }}
                    >
                      <div style={{ fontSize: 12, color: "#6b7280" }}>Belum Ada Soal (0)</div>
                      <div style={{ fontSize: 20, fontWeight: 700, color: "#dc2626" }}>
                        {summary.catalog_missing_topics}
                      </div>
                    </div>
                  </>
                )}

                <div
                  style={{
                    padding: "10px 12px",
                    borderRadius: 8,
                    border: "1px solid var(--line, #e5e7eb)",
                    background: "var(--bg-soft, #f8fafc)",
                  }}
                >
                  <div style={{ fontSize: 12, color: "#6b7280" }}>Belum Diklasifikasi</div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: "#d97706" }}>
                    {summary.unclassified_count}
                  </div>
                </div>
              </div>

              {summary.has_catalog && (
                <>
                  {filteredCatalogItems.length === 0 ? (
                    <div className="empty-message">
                      Tidak ada topik kisi-kisi pada filter ini.
                    </div>
                  ) : (
                    <div
                      className="table-container"
                      style={{ maxHeight: 360, overflowY: "auto", marginBottom: 14 }}
                    >
                      <table className="score-table is-compact">
                        <thead>
                          <tr>
                            <th className="is-left">Materi &amp; Sub Materi</th>
                            <th className="is-center">Fase / Kelas</th>
                            <th className="is-center">Total</th>
                            <th className="is-center">M / S / Su</th>
                            <th className="is-center">Aksi</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredCatalogItems.map((item, idx) => (
                            <tr key={`${item.materi}-${item.sub_materi}-${idx}`}>
                              <td>
                                <div className="score-primary is-strong">
                                  {item.sub_materi}
                                </div>
                                <small style={{ color: "#6b7280" }}>{item.materi}</small>
                              </td>
                              <td className="is-center">
                                {[item.fase, item.kelas].filter(Boolean).join(" · ") || "-"}
                              </td>
                              <td
                                className="is-center"
                                style={{
                                  fontWeight: 700,
                                  color:
                                    item.total_questions === 0
                                      ? "#dc2626"
                                      : item.total_questions < 5
                                        ? "#d97706"
                                        : "#059669",
                                }}
                              >
                                {item.total_questions}
                              </td>
                              <td className="is-center" style={{ fontSize: 12.5 }}>
                                {item.easy_count} / {item.medium_count} / {item.hard_count}
                              </td>
                              <td className="is-center">
                                <button
                                  type="button"
                                  className="secondary-button"
                                  style={{ padding: "4px 10px", fontSize: 12 }}
                                  onClick={() => handleCreateClick(item)}
                                >
                                  ✨ Buat Soal
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              )}

              {!summary.has_catalog && (
                <div
                  style={{
                    fontSize: 13,
                    color: "#4b5563",
                    marginBottom: 10,
                  }}
                >
                  Mata pelajaran ini belum memiliki kisi-kisi resmi di katalog. Berikut rangkuman
                  materi yang sudah ada di Bank Soal:
                </div>
              )}

              {summary.other_items && summary.other_items.length > 0 && (
                <div>
                  {summary.has_catalog && (
                    <h4 style={{ margin: "10px 0 8px", fontSize: 13.5 }}>
                      Materi Tambahan di Luar Kisi-Kisi Resmi ({summary.other_items.length})
                    </h4>
                  )}
                  <div className="table-container" style={{ maxHeight: 240, overflowY: "auto" }}>
                    <table className="score-table is-compact">
                      <thead>
                        <tr>
                          <th className="is-left">Materi &amp; Sub Materi</th>
                          <th className="is-center">Fase / Kelas</th>
                          <th className="is-center">Total</th>
                          <th className="is-center">M / S / Su</th>
                        </tr>
                      </thead>
                      <tbody>
                        {summary.other_items.map((item, idx) => (
                          <tr key={`${item.materi}-${item.sub_materi}-other-${idx}`}>
                            <td>
                              <div className="score-primary is-strong">{item.materi}</div>
                              <small style={{ color: "#6b7280" }}>{item.sub_materi}</small>
                            </td>
                            <td className="is-center">
                              {[item.fase, item.kelas].filter(Boolean).join(" · ") || "-"}
                            </td>
                            <td className="is-center" style={{ fontWeight: 700 }}>
                              {item.total_questions}
                            </td>
                            <td className="is-center" style={{ fontSize: 12.5 }}>
                              {item.easy_count} / {item.medium_count} / {item.hard_count}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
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

export default QuestionCoverageModal;
