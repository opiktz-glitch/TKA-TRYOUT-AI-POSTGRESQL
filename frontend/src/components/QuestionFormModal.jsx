import React from 'react';

import QuestionImage from './QuestionImage';
import OptionsEditor from './OptionsEditor';
import ExplanationField from './ExplanationField';

export default function QuestionFormModal({
showModal,
  closeModal,
  editingQuestion,
  openAiModalForEdit,
  handleSubmit,
  saving,
  aiConsistencyWarning,
  aiGeneratedNotice,
  form,
  handleChange,
  subjects,
  DIFFICULTIES,
  aiImageDescription,
  imagePreviewUrl,
  removeExistingImage,
  handleImageFileChange,
  handleRemoveImageClick,
  handleOptionTextChange,
  handleCorrectAnswer,
  addOption,
  removeOption,
  IconBook,
  setShowGuideModal,
  editAiGate
}) {
  if (!showModal) return null;
  
  return (
    <>

      {showModal && (
        <div className="modal-overlay">
          <div className="modal question-modal">
            <div className="modal-header">
              <div>
                <h2>{editingQuestion ? "Edit Soal" : "Tambah Soal"}</h2>

                <p>
                  {editingQuestion
                    ? "Perbaharui data soal pilihan ganda"
                    : "Tambahkan soal pilihan ganda baru"}
                </p>
              </div>

              <button type="button" className="modal-close" aria-label="Tutup dialog" onClick={closeModal} disabled={saving}>
                ×
              </button>
            </div>

            {editingQuestion && (
              <div
                style={{
                  // Modal (.modal) sudah punya padding 24px sendiri, jadi wrapper
                  // ini TIDAK boleh menambah padding horizontal lagi.
                  // Tombol + teks penjelasan diletakkan di tengah modal.
                  padding: 0,
                  marginTop: "16px",
                  marginBottom: "16px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  textAlign: "center",
                }}
              >
                {editAiGate.message && (
                  <div
                    className="form-error-message"
                    style={{ marginBottom: "10px", width: "100%", textAlign: "left" }}
                  >
                    {editAiGate.message}
                  </div>
                )}

                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => editAiGate.run(openAiModalForEdit)}
                  disabled={editAiGate.checking || saving}
                >
                  {editAiGate.checking ? "Mengecek AI..." : "✨ Edit dengan AI"}
                </button>

                <p
                  style={{
                    fontSize: "12px",
                    color: "#6b7280",
                    marginTop: "8px",
                    marginBottom: "0",
                    maxWidth: "560px",
                  }}
                >
                  AI akan membuatkan draft soal pengganti untuk soal ini. Draft akan mengisi form di
                  bawah — Anda tetap bisa edit manual sebelum menekan "Simpan Perubahan".
                </p>
              </div>
            )}

            <form onSubmit={handleSubmit}>
              {aiConsistencyWarning && (
                <div className="form-error-message" style={{ marginBottom: "15px" }}>
                  ⚠️ {aiConsistencyWarning}
                </div>
              )}

              {aiGeneratedNotice && (
                <div className="success-message" style={{ marginBottom: "15px" }}>
                  ✨ Soal ini dibuat oleh AI. Periksa dan edit bila perlu sebelum menyimpan —
                  pastikan jawaban yang ditandai benar sudah tepat.
                </div>
              )}

              <div className="form-group">
                <label htmlFor="question-code">Kode / Nomor Soal (Opsional)</label>
                <input
                  id="question-code"
                  type="text"
                  name="question_code"
                  maxLength={40}
                  placeholder="Kosongkan untuk otomatis (mis. MTK-0001)"
                  value={form.question_code || ""}
                  onChange={handleChange}
                  disabled={saving}
                />
                <small style={{ color: "#6b7280", fontSize: "12px" }}>
                  Kode harus unik di organisasi Anda; tidak dapat menyimpan kode yang sama dengan soal lain.
                </small>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="question-subject">Mata Pelajaran *</label>

                  <select
                    id="question-subject"
                    name="subject_id"
                    value={form.subject_id}
                    onChange={handleChange}
                    disabled={saving}
                    required
                  >
                    <option value="">-- Pilih Mata Pelajaran --</option>

                    {subjects
                      .filter((subject) => subject.is_active)
                      .map((subject) => (
                        <option key={subject.id} value={subject.id}>
                          {subject.code} - {subject.name}
                        </option>
                      ))}
                  </select>
                </div>

                <div className="form-group">
                  <label htmlFor="question-difficulty">Tingkat Kesulitan *</label>

                  <select
                    id="question-difficulty"
                    name="difficulty"
                    value={form.difficulty}
                    onChange={handleChange}
                    disabled={saving}
                    required
                  >
                    {DIFFICULTIES.map((difficulty) => (
                      <option key={difficulty.value} value={difficulty.value}>
                        {difficulty.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="question-type">Jenis Soal *</label>

                  <select
                    id="question-type"
                    name="question_type"
                    value={form.question_type}
                    onChange={handleChange}
                    disabled={saving}
                    required
                  >
                    <option value="MULTIPLE_CHOICE">Pilihan Ganda (PG)</option>
                    <option value="MULTIPLE_RESPONSE">Pilihan Ganda Kompleks - Pilihan Jamak (PGK-MCMA)</option>
                    <option value="TRUE_FALSE">Pilihan Ganda Kompleks - Kategori (Benar/Salah)</option>
                  </select>
                </div>
              </div>

              {form.question_type === "TRUE_FALSE" && (
                <div className="form-row" style={{ display: "flex", gap: "15px", marginBottom: "15px" }}>
                  <div className="form-group" style={{ flex: 1, margin: 0 }}>
                    <label htmlFor="question-true-label">Label Kolom Kiri (Positif) *</label>
                    <input
                      id="question-true-label"
                      type="text"
                      name="true_label"
                      value={form.true_label}
                      onChange={handleChange}
                      placeholder="Misal: Benar, Fakta, Sesuai"
                      disabled={saving}
                      required
                    />
                  </div>
                  <div className="form-group" style={{ flex: 1, margin: 0 }}>
                    <label htmlFor="question-false-label">Label Kolom Kanan (Negatif) *</label>
                    <input
                      id="question-false-label"
                      type="text"
                      name="false_label"
                      value={form.false_label}
                      onChange={handleChange}
                      placeholder="Misal: Salah, Opini, Tidak Sesuai"
                      disabled={saving}
                      required
                    />
                  </div>
                </div>
              )}

              <div className="form-group">
                <label htmlFor="question-stimulus-text">
                  Teks Pengantar / Perintah / Deskripsi (opsional — tampil di paling atas)
                </label>

                <textarea
                  id="question-stimulus-text"
                  name="stimulus_text"
                  value={form.stimulus_text || ""}
                  onChange={handleChange}
                  placeholder="Contoh: Perhatikan gambar berikut! atau tuliskan teks bacaan/deskripsi pengantar..."
                  rows="3"
                  disabled={saving}
                />
              </div>

              <div className="form-group">
                <label htmlFor="question-text">Pertanyaan Inti *</label>

                <textarea
                  id="question-text"
                  name="question_text"
                  value={form.question_text}
                  onChange={handleChange}
                  placeholder="Tuliskan pertanyaan inti..."
                  rows="4"
                  disabled={saving}
                  required
                />
              </div>

              {(imagePreviewUrl || (!removeExistingImage && editingQuestion?.has_image)) && (
                <div className="form-group">
                  <label htmlFor="question-image-position">Posisi Gambar</label>
                  <select
                    id="question-image-position"
                    name="image_position"
                    value={form.image_position || "AFTER_STIMULUS"}
                    onChange={handleChange}
                    disabled={saving}
                  >
                    <option value="AFTER_STIMULUS">
                      Di atas pertanyaan (Pengantar → Gambar → Pertanyaan)
                    </option>
                    <option value="AFTER_QUESTION">
                      Di bawah pertanyaan (Pengantar → Pertanyaan → Gambar)
                    </option>
                  </select>
                  <small style={{ display: "block", marginTop: 4, color: "#6b7280" }}>
                    Urutan tampil:{" "}
                    {[
                      (form.stimulus_text || "").trim() ? "Pengantar" : null,
                      (form.image_position || "AFTER_STIMULUS") === "AFTER_QUESTION"
                        ? "Pertanyaan"
                        : "Gambar",
                      (form.image_position || "AFTER_STIMULUS") === "AFTER_QUESTION"
                        ? "Gambar"
                        : "Pertanyaan",
                      "Jawaban",
                    ]
                      .filter(Boolean)
                      .join(" → ")}
                  </small>
                </div>
              )}

              <div className="form-group">
                <label htmlFor="question-image">Gambar Soal (opsional)</label>

                {aiImageDescription && (
                  <div className="success-message" style={{ marginBottom: 10 }}>
                    ✨ Saran ilustrasi dari AI (bukan gambar jadi — siapkan/unggah sendiri gambar
                    yang sesuai):
                    <br />
                    <em>{aiImageDescription}</em>
                  </div>
                )}

                {imagePreviewUrl && (
                  <img
                    src={imagePreviewUrl}
                    alt="Preview gambar soal"
                    className="question-image-form-preview"
                  />
                )}

                {!imagePreviewUrl && !removeExistingImage && editingQuestion?.has_image && (
                  <QuestionImage
                    questionId={editingQuestion.id}
                    alt="Gambar soal saat ini"
                    className="question-image-form-preview"
                  />
                )}

                <input
                  id="question-image"
                  type="file"
                  accept="image/*"
                  onChange={handleImageFileChange}
                  disabled={saving}
                />

                <span className="form-hint">
                  Format apa saja (JPG/PNG/dll), maksimal 5 MB — otomatis dikompres & diubah ke WebP
                  saat disimpan.
                </span>

                {(imagePreviewUrl || (editingQuestion?.has_image && !removeExistingImage)) && (
                  <button
                    type="button"
                    className="btn-link-danger"
                    onClick={handleRemoveImageClick}
                    disabled={saving}
                  >
                    Hapus gambar
                  </button>
                )}

                </div>

              <OptionsEditor
                options={form.options}
                name="correct_answer"
                required
                disabled={saving}
                isTrueFalse={form.question_type === "TRUE_FALSE"}
                isMultipleResponse={form.question_type === "MULTIPLE_RESPONSE"}
                onTextChange={handleOptionTextChange}
                onCorrectChange={handleCorrectAnswer}
                onAddOption={addOption}
                onRemoveOption={removeOption}
                trueLabel={form.true_label}
                falseLabel={form.false_label}
              />

              <ExplanationField
                value={form.explanation}
                onTextChange={(text) =>
                  handleChange(
                    typeof text === "string" 
                      ? { target: { name: "explanation", value: text } }
                      : text
                  )
                }
                disabled={saving}
                questionText={form.question_text}
                options={form.options}
                subjectId={form.subject_id}
                questionType={form.question_type}
                hasImage={
                  Boolean(imagePreviewUrl) ||
                  Boolean(editingQuestion?.has_image && !removeExistingImage) ||
                  Boolean(aiImageDescription)
                }
                questionId={editingQuestion?.id}
              />

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="question-points">Bobot Soal *</label>

                  <input
                    id="question-points"
                    type="number"
                    name="points"
                    value={form.points}
                    onChange={handleChange}
                    min="0.1"
                    step="0.1"
                    disabled={saving}
                    required
                  />
                </div>

                <div
                  className="form-checkbox"
                  style={{ alignSelf: "flex-end", paddingBottom: "8px" }}
                >
                  <input
                    type="checkbox"
                    name="is_active"
                    checked={form.is_active}
                    onChange={handleChange}
                    id="is_active"
                    disabled={saving}
                  />

                  <label htmlFor="is_active">Soal aktif</label>
                </div>
              </div>

              <details style={{ marginTop: 8, marginBottom: 12 }}>
                <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 600 }}>
                  Metadata Kurikulum (Opsional — terisi otomatis oleh AI)
                </summary>
                <div className="form-row" style={{ marginTop: 10 }}>
                  <div className="form-group">
                    <label htmlFor="question-fase">Fase</label>
                    <select
                      id="question-fase"
                      name="fase"
                      value={form.fase || ""}
                      onChange={handleChange}
                      disabled={saving}
                    >
                      <option value="">Otomatis (AI)</option>
                      <option value="Fase A">Fase A (Kelas 1-2)</option>
                      <option value="Fase B">Fase B (Kelas 3-4)</option>
                      <option value="Fase C">Fase C (Kelas 5-6)</option>
                    </select>
                  </div>
                  <div className="form-group">
                    <label htmlFor="question-kelas">Kelas</label>
                    <select
                      id="question-kelas"
                      name="kelas"
                      value={form.kelas || ""}
                      onChange={handleChange}
                      disabled={saving}
                    >
                      <option value="">Otomatis (AI)</option>
                      <option value="Kelas 1">Kelas 1</option>
                      <option value="Kelas 2">Kelas 2</option>
                      <option value="Kelas 3">Kelas 3</option>
                      <option value="Kelas 4">Kelas 4</option>
                      <option value="Kelas 5">Kelas 5</option>
                      <option value="Kelas 6">Kelas 6</option>
                      <option value="Kelas 1-2">Kelas 1-2</option>
                      <option value="Kelas 3-4">Kelas 3-4</option>
                      <option value="Kelas 5-6">Kelas 5-6</option>
                    </select>
                  </div>
                </div>
                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="question-materi">Materi</label>
                    <input
                      id="question-materi"
                      type="text"
                      name="materi"
                      value={form.materi || ""}
                      onChange={handleChange}
                      placeholder="Kosongkan untuk diisi otomatis AI"
                      maxLength={150}
                      disabled={saving}
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="question-sub-materi">Sub Materi</label>
                    <input
                      id="question-sub-materi"
                      type="text"
                      name="sub_materi"
                      value={form.sub_materi || ""}
                      onChange={handleChange}
                      placeholder="Kosongkan untuk diisi otomatis AI"
                      maxLength={150}
                      disabled={saving}
                    />
                  </div>
                </div>
              </details>

              <div className="modal-footer">
                <button
                  type="button"
                  className="guide-button"
                  onClick={() => setShowGuideModal(true)}
                >
                  <IconBook size={15} />
                  Panduan
                </button>

                <button
                  type="button"
                  className="secondary-button"
                  onClick={closeModal}
                  disabled={saving}
                >
                  Batal
                </button>

                <button type="submit" className="primary-button" disabled={saving}>
                  {saving ? "Menyimpan..." : "Simpan Soal"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </>
  );
}
