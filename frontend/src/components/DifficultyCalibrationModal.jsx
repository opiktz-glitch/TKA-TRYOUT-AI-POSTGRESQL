import { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { DIFFICULTIES } from "../data/questionConstants";
import {
  applyDifficultyCalibration,
  getDifficultyCalibrationSuggestions,
  reclassifyDifficultyBatch,
} from "../services/api";

function difficultyLabel(value) {
  const found = DIFFICULTIES.find((item) => item.value === value);
  return found ? found.label : value || "-";
}

function DifficultyCalibrationModal({ subjects = [], onClose, onApplied }) {
  const [activeTab, setActiveTab] = useState("empirical");

  // State tab 1: Kalibrasi dari Data Siswa
  const [minAnswers, setMinAnswers] = useState(20);
  const [subjectId, setSubjectId] = useState("");
  const [items, setItems] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState("");

  // State tab 2: Evaluasi Ulang AI (Soal Lama)
  const [aiSubjectId, setAiSubjectId] = useState("");
  const [targetDifficulty, setTargetDifficulty] = useState("MEDIUM");
  const [skipCalibrated, setSkipCalibrated] = useState(true);
  const [afterId, setAfterId] = useState(0);
  const [aiRunning, setAiRunning] = useState(false);
  const [aiStats, setAiStats] = useState({
    processed: 0,
    changed: 0,
    remaining: null,
    lastMessage: "",
  });
  const stopRequestedRef = useRef(false);
  const anyUpdatedRef = useRef(false);

  useEffect(() => {
    if (activeTab !== "empirical") {
      return;
    }
    let cancelled = false;
    async function fetchSuggestions() {
      try {
        setLoading(true);
        setError("");
        const data = await getDifficultyCalibrationSuggestions({
          minAnswers,
          subjectId: subjectId || null,
        });
        if (cancelled) {
          return;
        }
        const list = data?.items || [];
        setItems(list);
        setSelectedIds(list.map((item) => item.question_id));
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Gagal memuat saran kalibrasi tingkat kesulitan");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }
    fetchSuggestions();
    return () => {
      cancelled = true;
    };
  }, [activeTab, minAnswers, subjectId]);

  function toggleSelection(questionId) {
    setSelectedIds((prev) =>
      prev.includes(questionId)
        ? prev.filter((id) => id !== questionId)
        : [...prev, questionId]
    );
  }

  function toggleAll() {
    if (selectedIds.length === items.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(items.map((item) => item.question_id));
    }
  }

  async function handleApplyEmpirical() {
    const payloadItems = items
      .filter((item) => selectedIds.includes(item.question_id))
      .map((item) => ({
        question_id: item.question_id,
        difficulty: item.suggested_difficulty,
      }));

    if (payloadItems.length === 0) {
      return;
    }

    try {
      setApplying(true);
      const res = await applyDifficultyCalibration(payloadItems);
      toast.success(res.message || "Tingkat kesulitan berhasil diperbarui");
      if (onApplied) {
        onApplied();
      }
      onClose();
    } catch (err) {
      toast.error(err.message || "Gagal menerapkan kalibrasi");
    } finally {
      setApplying(false);
    }
  }

  function resetAiCursor() {
    setAfterId(0);
    setAiStats({
      processed: 0,
      changed: 0,
      remaining: null,
      lastMessage: "",
    });
  }

  async function runAiReclassify({ continuous = false } = {}) {
    if (aiRunning) {
      return;
    }
    stopRequestedRef.current = false;
    setAiRunning(true);

    let cursor = afterId;
    let totalProcessed = aiStats.processed;
    let totalChanged = aiStats.changed;

    try {
      while (!stopRequestedRef.current) {
        const res = await reclassifyDifficultyBatch({
          limit: 15,
          afterId: cursor,
          subjectId: aiSubjectId || null,
          currentDifficulty: targetDifficulty || null,
          skipCalibratedMinAnswers: skipCalibrated ? 20 : 0,
        });

        totalProcessed += res.processed_count || 0;
        totalChanged += res.changed_count || 0;
        cursor = res.next_after_id ?? cursor;
        if ((res.changed_count || 0) > 0) {
          anyUpdatedRef.current = true;
        }

        setAfterId(cursor);
        setAiStats({
          processed: totalProcessed,
          changed: totalChanged,
          remaining: res.remaining_count ?? 0,
          lastMessage: res.message || "",
        });

        if (!continuous || (res.remaining_count || 0) === 0 || (res.processed_count || 0) === 0) {
          break;
        }
      }

      if (anyUpdatedRef.current && onApplied) {
        onApplied();
      }
      if (totalProcessed > 0) {
        toast.success(
          `Evaluasi AI selesai: ${totalProcessed} soal diproses (${totalChanged} berubah).`
        );
      }
    } catch (err) {
      toast.error(err.message || "Gagal mengevaluasi tingkat kesulitan dengan AI");
    } finally {
      setAiRunning(false);
    }
  }

  function handleClose() {
    if (aiRunning) {
      stopRequestedRef.current = true;
      return;
    }
    if (anyUpdatedRef.current && onApplied) {
      onApplied();
    }
    onClose();
  }

  return (
    <div
      className="modal-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="difficulty-calibration-title"
    >
      <div className="modal-card" style={{ maxWidth: 880, width: "95%" }}>
        <div className="modal-header">
          <div>
            <h2 id="difficulty-calibration-title">
              Kalibrasi &amp; Evaluasi Tingkat Kesulitan
            </h2>
            <p className="modal-subtitle">
              Perbarui tingkat kesulitan soal secara akurat dari data jawaban siswa atau evaluasi ulang AI.
            </p>
          </div>
          <button
            type="button"
            className="modal-close"
            onClick={handleClose}
            aria-label="Tutup modal kalibrasi"
          >
            ✕
          </button>
        </div>

        <div className="modal-body">
          <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
            <button
              type="button"
              className={activeTab === "empirical" ? "primary-button" : "secondary-button"}
              onClick={() => setActiveTab("empirical")}
              disabled={aiRunning}
            >
              📊 Dari Data Siswa
            </button>
            <button
              type="button"
              className={activeTab === "ai" ? "primary-button" : "secondary-button"}
              onClick={() => setActiveTab("ai")}
              disabled={applying}
            >
              ✨ Evaluasi Ulang AI (Soal Lama)
            </button>
          </div>

          {activeTab === "empirical" && (
            <>
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: 12,
                  marginBottom: 14,
                  alignItems: "end",
                }}
              >
                <div className="form-group" style={{ marginBottom: 0, minWidth: 160 }}>
                  <label htmlFor="calibration-min-answers">Minimal Jawaban</label>
                  <select
                    id="calibration-min-answers"
                    value={minAnswers}
                    onChange={(e) => setMinAnswers(Number(e.target.value))}
                    disabled={loading || applying}
                  >
                    <option value={10}>10 jawaban</option>
                    <option value={20}>20 jawaban</option>
                    <option value={30}>30 jawaban</option>
                    <option value={50}>50 jawaban</option>
                  </select>
                </div>

                <div className="form-group" style={{ marginBottom: 0, minWidth: 200 }}>
                  <label htmlFor="calibration-subject">Mata Pelajaran</label>
                  <select
                    id="calibration-subject"
                    value={subjectId}
                    onChange={(e) => setSubjectId(e.target.value)}
                    disabled={loading || applying}
                  >
                    <option value="">Semua Mata Pelajaran</option>
                    {subjects.map((subj) => (
                      <option key={subj.id} value={subj.id}>
                        {subj.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {loading && (
                <div className="loading-message">Menganalisis data jawaban siswa...</div>
              )}

              {error && <div className="error-message">{error}</div>}

              {!loading && !error && items.length === 0 && (
                <div className="empty-message">
                  Belum ada soal yang perlu dikalibrasi untuk batas minimal {minAnswers} jawaban.
                </div>
              )}

              {!loading && !error && items.length > 0 && (
                <div className="table-container" style={{ maxHeight: 380, overflowY: "auto" }}>
                  <table className="score-table is-compact">
                    <thead>
                      <tr>
                        <th className="is-center" style={{ width: 40 }}>
                          <input
                            type="checkbox"
                            aria-label="Pilih semua soal"
                            checked={selectedIds.length === items.length}
                            onChange={toggleAll}
                          />
                        </th>
                        <th className="is-left">Soal</th>
                        <th className="is-center">Saat Ini</th>
                        <th className="is-center">Saran</th>
                        <th className="is-center">Akurasi Siswa</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((item) => (
                        <tr key={item.question_id}>
                          <td className="is-center">
                            <input
                              type="checkbox"
                              aria-label={`Pilih soal ${item.question_id}`}
                              checked={selectedIds.includes(item.question_id)}
                              onChange={() => toggleSelection(item.question_id)}
                            />
                          </td>
                          <td>
                            <div
                              className="score-primary"
                              style={{
                                maxWidth: 360,
                                overflow: "hidden",
                                textOverflow: "ellipsis",
                                whiteSpace: "nowrap",
                              }}
                              title={item.question_text}
                            >
                              {item.question_text}
                            </div>
                            <small style={{ color: "#6b7280" }}>
                              {item.subject_name}
                              {item.kelas ? ` · Kelas ${item.kelas}` : ""}
                            </small>
                          </td>
                          <td className="is-center">
                            {difficultyLabel(item.current_difficulty)}
                          </td>
                          <td
                            className="is-center"
                            style={{ fontWeight: 700, color: "var(--accent-hover)" }}
                          >
                            {difficultyLabel(item.suggested_difficulty)}
                          </td>
                          <td className="is-center">
                            {item.accuracy_percentage}% ({item.correct_count}/{item.total_answered})
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}

          {activeTab === "ai" && (
            <>
              <p style={{ marginTop: 0, marginBottom: 12, color: "#4b5563", fontSize: 13.5 }}>
                Mode ini hanya memperbarui kolom <strong>Tingkat Kesulitan</strong> menggunakan AI
                berdasarkan konteks Kelas/Fase soal, tanpa mengubah Materi, Sub Materi, atau Fase
                yang sudah ada.
              </p>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                  gap: 12,
                  marginBottom: 12,
                }}
              >
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label htmlFor="ai-reclassify-subject">Mata Pelajaran</label>
                  <select
                    id="ai-reclassify-subject"
                    value={aiSubjectId}
                    onChange={(e) => {
                      setAiSubjectId(e.target.value);
                      resetAiCursor();
                    }}
                    disabled={aiRunning}
                  >
                    <option value="">Semua Mata Pelajaran</option>
                    {subjects.map((subj) => (
                      <option key={subj.id} value={subj.id}>
                        {subj.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label htmlFor="ai-reclassify-target">Target Kesulitan Saat Ini</label>
                  <select
                    id="ai-reclassify-target"
                    value={targetDifficulty}
                    onChange={(e) => {
                      setTargetDifficulty(e.target.value);
                      resetAiCursor();
                    }}
                    disabled={aiRunning}
                  >
                    <option value="MEDIUM">Hanya Sedang (Default Lama)</option>
                    <option value="">Semua Tingkat Kesulitan</option>
                    <option value="EASY">Hanya Mudah</option>
                    <option value="HARD">Hanya Sulit</option>
                  </select>
                </div>
              </div>

              <label
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 8,
                  fontSize: 13.5,
                  marginBottom: 14,
                  cursor: "pointer",
                }}
              >
                <input
                  type="checkbox"
                  checked={skipCalibrated}
                  onChange={(e) => {
                    setSkipCalibrated(e.target.checked);
                    resetAiCursor();
                  }}
                  disabled={aiRunning}
                />
                Lewati soal yang sudah memiliki ≥ 20 jawaban siswa (prioritaskan kalibrasi data riil)
              </label>

              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: 8,
                  border: "1px solid var(--line, #e5e7eb)",
                  background: "var(--bg-soft, #f8fafc)",
                  fontSize: 13.5,
                }}
              >
                <div>
                  <strong>Progres sesi ini:</strong> Diproses {aiStats.processed} soal · Berubah{" "}
                  {aiStats.changed} soal
                  {aiStats.remaining !== null ? ` · Tersisa ${aiStats.remaining} soal` : ""}
                </div>
                {aiStats.lastMessage && (
                  <div style={{ marginTop: 4, color: "#4b5563" }}>{aiStats.lastMessage}</div>
                )}
              </div>
            </>
          )}
        </div>

        <div className="modal-footer">
          <button
            type="button"
            className="secondary-button"
            onClick={handleClose}
            disabled={applying}
          >
            {aiRunning ? "Menunggu batch selesai..." : "Tutup"}
          </button>

          {activeTab === "empirical" ? (
            <button
              type="button"
              className="primary-button"
              onClick={handleApplyEmpirical}
              disabled={loading || applying || selectedIds.length === 0}
            >
              {applying
                ? "Menerapkan..."
                : `Terapkan (${selectedIds.length} Soal)`}
            </button>
          ) : (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {afterId > 0 && !aiRunning && (
                <button
                  type="button"
                  className="secondary-button"
                  onClick={resetAiCursor}
                >
                  Mulai dari Awal
                </button>
              )}
              {aiRunning ? (
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => {
                    stopRequestedRef.current = true;
                  }}
                >
                  Hentikan Setelah Batch Ini
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => runAiReclassify({ continuous: false })}
                  >
                    Proses 1 Batch (15 Soal)
                  </button>
                  <button
                    type="button"
                    className="primary-button"
                    onClick={() => runAiReclassify({ continuous: true })}
                  >
                    Jalankan Otomatis
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default DifficultyCalibrationModal;
