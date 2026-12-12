import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import {
  checkReviewPracticeAnswer,
  getReviewPracticeQuestions,
  getStudentBookmarks,
  toggleStudentBookmark,
} from "../services/api";
import QuestionContent from "./QuestionContent";
import "./StudentReviewPracticeModal.css";

function serializeAnswer(question, draft) {
  if (!draft) return "";
  if (question.question_type === "TRUE_FALSE") {
    const entries = (question.options || [])
      .map((opt) => {
        const val = draft[opt.option_code];
        return val === "T" || val === "F" ? `${opt.option_code}:${val}` : null;
      })
      .filter(Boolean);
    return entries.length === (question.options || []).length
      ? entries.join(",")
      : "";
  }
  if (question.question_type === "MULTIPLE_RESPONSE") {
    return Array.isArray(draft) ? draft.join(",") : "";
  }
  return typeof draft === "string" ? draft : "";
}

export default function StudentReviewPracticeModal({
  mode = "wrong",
  onClose,
  onSummaryChange,
}) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [drafts, setDrafts] = useState({});
  const [checkedResults, setCheckedResults] = useState({});
  const [checking, setChecking] = useState(false);
  const [bookmarkedIds, setBookmarkedIds] = useState([]);
  const [togglingBookmark, setTogglingBookmark] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        setLoading(true);
        const [qRes, bRes] = await Promise.all([
          getReviewPracticeQuestions(mode, null, 20),
          getStudentBookmarks().catch(() => ({ question_ids: [] })),
        ]);
        if (cancelled) return;
        setQuestions(qRes.questions || []);
        setBookmarkedIds(bRes.question_ids || []);
      } catch (err) {
        if (!cancelled) {
          toast.error(err.message || "Gagal memuat soal latihan.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [mode]);

  const currentQuestion = questions[currentIndex] || null;
  const currentResult = currentQuestion
    ? checkedResults[currentQuestion.question_id]
    : null;
  const currentDraft = currentQuestion
    ? drafts[currentQuestion.question_id]
    : undefined;
  const isBookmarked = Boolean(
    currentQuestion && bookmarkedIds.includes(currentQuestion.question_id)
  );

  async function handleCheckAnswer() {
    if (!currentQuestion) return;
    const serialized = serializeAnswer(currentQuestion, currentDraft);
    if (!serialized) {
      toast.error("Pilih jawaban terlebih dahulu.");
      return;
    }
    try {
      setChecking(true);
      const res = await checkReviewPracticeAnswer(
        currentQuestion.question_id,
        serialized
      );
      setCheckedResults((prev) => ({
        ...prev,
        [currentQuestion.question_id]: res,
      }));
    } catch (err) {
      toast.error(err.message || "Gagal memeriksa jawaban.");
    } finally {
      setChecking(false);
    }
  }

  async function handleToggleBookmark() {
    if (!currentQuestion) return;
    try {
      setTogglingBookmark(true);
      const res = await toggleStudentBookmark(currentQuestion.question_id);
      setBookmarkedIds((prev) =>
        res.bookmarked
          ? Array.from(new Set([...prev, currentQuestion.question_id]))
          : prev.filter((id) => id !== currentQuestion.question_id)
      );
      toast.success(
        res.bookmarked ? "Soal disimpan ke bookmark" : "Bookmark soal dihapus"
      );
      if (onSummaryChange) onSummaryChange();
    } catch (err) {
      toast.error(err.message || "Gagal mengubah bookmark.");
    } finally {
      setTogglingBookmark(false);
    }
  }

  const title =
    mode === "bookmarks"
      ? "Latihan Soal Bookmark"
      : "Latihan Ulang Soal yang Pernah Salah";

  return (
    <div className="modal-overlay">
      <div
        className="modal review-practice-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-practice-title"
      >
        <div className="modal-header">
          <div>
            <h2 id="review-practice-title">{title}</h2>
            <p>
              Jawab soal untuk melihat kunci jawaban dan pembahasan tanpa memengaruhi
              nilai resmi.
            </p>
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
            <div className="loading-message">Menyiapkan soal latihan...</div>
          ) : questions.length === 0 ? (
            <div className="empty-message">
              {mode === "bookmarks"
                ? "Belum ada soal yang Anda bookmark."
                : "Belum ada soal salah dari riwayat tryout Anda."}
            </div>
          ) : (
            <>
              <div className="review-practice-top">
                <span className="review-practice-meta">
                  Soal {currentIndex + 1} dari {questions.length} ·{" "}
                  {[
                    currentQuestion.subject_name,
                    currentQuestion.sub_materi || currentQuestion.materi,
                  ]
                    .filter(Boolean)
                    .join(" · ") || "Latihan Mandiri"}
                </span>

                <button
                  type="button"
                  className={isBookmarked ? "primary-button" : "secondary-button"}
                  disabled={togglingBookmark}
                  onClick={handleToggleBookmark}
                >
                  {isBookmarked ? "★ Tersimpan di Bookmark" : "☆ Bookmark Soal"}
                </button>
              </div>

              <div className="review-practice-card">
                <QuestionContent
                  question={currentQuestion}
                  imageId={currentQuestion.question_id}
                  imageAlt={`Gambar soal ${currentIndex + 1}`}
                  imageClassName="question-image-attempt"
                  textStyle={{ fontSize: 14, marginBottom: 10, lineHeight: 1.6 }}
                />

                <div className="review-practice-options">
                  {currentQuestion.question_type === "TRUE_FALSE" ? (
                    (currentQuestion.options || []).map((opt) => {
                      const val = currentDraft?.[opt.option_code] || "";
                      return (
                        <div key={opt.option_code} className="review-practice-tf-row">
                          <span>
                            <strong>{opt.option_code}.</strong> {opt.option_text}
                          </span>
                          <div className="review-practice-tf-actions">
                            <button
                              type="button"
                              className={
                                val === "T" ? "primary-button" : "secondary-button"
                              }
                              disabled={Boolean(currentResult)}
                              onClick={() =>
                                setDrafts((prev) => ({
                                  ...prev,
                                  [currentQuestion.question_id]: {
                                    ...(prev[currentQuestion.question_id] || {}),
                                    [opt.option_code]: "T",
                                  },
                                }))
                              }
                            >
                              {currentQuestion.true_label || "Benar"}
                            </button>
                            <button
                              type="button"
                              className={
                                val === "F" ? "primary-button" : "secondary-button"
                              }
                              disabled={Boolean(currentResult)}
                              onClick={() =>
                                setDrafts((prev) => ({
                                  ...prev,
                                  [currentQuestion.question_id]: {
                                    ...(prev[currentQuestion.question_id] || {}),
                                    [opt.option_code]: "F",
                                  },
                                }))
                              }
                            >
                              {currentQuestion.false_label || "Salah"}
                            </button>
                          </div>
                        </div>
                      );
                    })
                  ) : currentQuestion.question_type === "MULTIPLE_RESPONSE" ? (
                    (currentQuestion.options || []).map((opt) => {
                      const selectedList = Array.isArray(currentDraft)
                        ? currentDraft
                        : [];
                      const checked = selectedList.includes(opt.option_code);
                      return (
                        <label
                          key={opt.option_code}
                          className={`review-practice-option${
                            checked ? " is-selected" : ""
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={Boolean(currentResult)}
                            onChange={() => {
                              const next = checked
                                ? selectedList.filter((c) => c !== opt.option_code)
                                : [...selectedList, opt.option_code];
                              setDrafts((prev) => ({
                                ...prev,
                                [currentQuestion.question_id]: next,
                              }));
                            }}
                          />
                          <span>
                            <strong>{opt.option_code}.</strong> {opt.option_text}
                          </span>
                        </label>
                      );
                    })
                  ) : (
                    (currentQuestion.options || []).map((opt) => {
                      const checked = currentDraft === opt.option_code;
                      return (
                        <label
                          key={opt.option_code}
                          className={`review-practice-option${
                            checked ? " is-selected" : ""
                          }`}
                        >
                          <input
                            type="radio"
                            name={`review-q-${currentQuestion.question_id}`}
                            checked={checked}
                            disabled={Boolean(currentResult)}
                            onChange={() =>
                              setDrafts((prev) => ({
                                ...prev,
                                [currentQuestion.question_id]: opt.option_code,
                              }))
                            }
                          />
                          <span>
                            <strong>{opt.option_code}.</strong> {opt.option_text}
                          </span>
                        </label>
                      );
                    })
                  )}
                </div>

                {!currentResult ? (
                  <div style={{ marginTop: 14 }}>
                    <button
                      type="button"
                      className="primary-button"
                      disabled={checking}
                      onClick={handleCheckAnswer}
                    >
                      {checking ? "Memeriksa..." : "Periksa Jawaban"}
                    </button>
                  </div>
                ) : (
                  <div
                    className={`review-practice-feedback ${
                      currentResult.is_correct ? "is-correct" : "is-wrong"
                    }`}
                  >
                    <div>
                      <strong>
                        {currentResult.is_correct
                          ? "Jawaban Benar!"
                          : "Jawaban Belum Tepat"}
                      </strong>{" "}
                      · Kunci:{" "}
                      <strong>
                        {(currentResult.correct_answers || []).join(", ") || "-"}
                      </strong>
                    </div>
                    {currentResult.explanation && (
                      <div className="review-practice-explanation">
                        <strong>Pembahasan:</strong>
                        <div>{currentResult.explanation}</div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </>
          )}
        </div>

        <div className="modal-footer">
          <div className="review-practice-nav">
            <div>
              {questions.length > 1 && (
                <>
                  <button
                    type="button"
                    className="secondary-button"
                    disabled={currentIndex === 0}
                    onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
                  >
                    Sebelumnya
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    style={{ marginLeft: 8 }}
                    disabled={currentIndex >= questions.length - 1}
                    onClick={() =>
                      setCurrentIndex((i) =>
                        Math.min(questions.length - 1, i + 1)
                      )
                    }
                  >
                    Berikutnya
                  </button>
                </>
              )}
            </div>
            <button type="button" className="secondary-button" onClick={onClose}>
              Tutup
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
