import React from "react";
import { IconEye, IconEdit, IconTrash } from "./Icons";
import { getSourceLabel } from "../data/questionConstants";

export default function QuestionTable({
  paginatedQuestions,
  getSubjectName,
  getDifficultyLabel,
  openPreviewModal,
  openEditModal,
  canDeleteQuestion,
  handleDelete,
  deletingId
}) {
  return (
                  <div className="table-container">
                    <table className="score-table">
                      <colgroup>
                        <col style={{ width: "54%" }} />
                        <col style={{ width: "9%" }} />
                        <col style={{ width: "10%" }} />
                        <col style={{ width: "11%" }} />
                        <col style={{ width: "16%" }} />
                      </colgroup>

                      <thead>
                        <tr>
                          <th className="is-left">Soal</th>
                          <th>Tingkat</th>
                          <th>Sumber</th>
                          <th>Status</th>
                          <th>Aksi</th>
                        </tr>
                      </thead>

                      <tbody>
                        {paginatedQuestions.map((question) => (
                          <tr key={question.id}>
                            <td>
                              <div
                                className="score-primary is-strong score-ellipsis"
                                title={question.question_text}
                              >
                                {question.question_text}
                              </div>
                              <div
                                className="score-secondary"
                                style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}
                                title={[question.kelas, question.materi, question.sub_materi]
                                  .filter(Boolean)
                                  .join(" · ")}
                              >
                                <span className="score-ellipsis" style={{ minWidth: 0 }}>
                                  {[
                                    question.question_code || `#${question.id}`,
                                    getSubjectName(question.subject_id),
                                    question.question_type === "TRUE_FALSE"
                                      ? "PGK-Kategori"
                                      : question.question_type === "MULTIPLE_RESPONSE"
                                        ? "PGK-MCMA"
                                        : "PG",
                                    question.kelas,
                                    question.sub_materi || question.materi,
                                  ]
                                    .filter(Boolean)
                                    .join(" · ")}
                                </span>
                                {question.source_question_id && (
                                  <span
                                    className="score-badge"
                                    style={{ background: "#eef2ff", color: "#3730a3" }}
                                  >
                                    Salinan
                                  </span>
                                )}
                                {question.has_image && (
                                  <span className="score-badge is-image">
                                    Bergambar
                                  </span>
                                )}
                              </div>
                            </td>

                            <td className="is-center is-nowrap">
                              <span
                                className={`score-badge is-${(question.difficulty || "").toLowerCase()}`}
                              >
                                {getDifficultyLabel(question.difficulty)}
                              </span>
                            </td>

                            <td className="is-center is-nowrap">
                              <span
                                className="score-badge"
                                style={{
                                  background:
                                    question.source === "AI_GENERATED"
                                      ? "#eef2ff"
                                      : question.source === "IMPORT_DOCUMENT"
                                        ? "#fef3c7"
                                        : question.source === "IMPORT_IMAGE"
                                          ? "#ecfeff"
                                          : "#f3f4f6",
                                  color:
                                    question.source === "AI_GENERATED"
                                      ? "#4338ca"
                                      : question.source === "IMPORT_DOCUMENT"
                                        ? "#b45309"
                                        : question.source === "IMPORT_IMAGE"
                                          ? "#0e7490"
                                          : "#4b5563",
                                }}
                              >
                                {getSourceLabel(question.source)}
                              </span>
                            </td>

                            <td className="is-center">
                              {question.is_active ? (
                                <span className="score-badge is-pass">Aktif</span>
                              ) : (
                                <span className="score-badge is-fail">Nonaktif</span>
                              )}

                              <div className="score-secondary management-status-detail">
                                {(question.explanation || "").trim() ? (
                                  <span className="score-badge is-complete">Lengkap</span>
                                ) : (
                                  <span className="score-badge is-incomplete">Tidak Lengkap</span>
                                )}
                              </div>
                            </td>

                            <td className="is-center is-nowrap">
                              <div
                                className="action-buttons management-table-actions"
                                style={{ flexWrap: "nowrap", gap: 6 }}
                              >
                                <button
                                  type="button"
                                  className="review-button"
                                  aria-label={`Preview soal ${question.question_text?.slice(0, 60) || ""}`}
                                  title="Preview Soal"
                                  onClick={() => openPreviewModal(question)}
                                >
                                  <IconEye size={16} />
                                </button>

                                <button
                                  type="button"
                                  className="edit-button"
                                  aria-label={`Edit soal ${question.question_text?.slice(0, 60) || ""}`}
                                  onClick={() => openEditModal(question)}
                                  title="Edit"
                                >
                                  <IconEdit size={16} />
                                </button>

                                {canDeleteQuestion(question) && (
                                  <button
                                    type="button"
                                    className="delete-button"
                                    aria-label={`Hapus soal ${question.question_text?.slice(0, 60) || ""}`}
                                    onClick={() => handleDelete(question)}
                                    disabled={deletingId === question.id}
                                    title="Hapus"
                                  >
                                    <IconTrash size={16} />
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

  );
}
