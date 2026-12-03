import React from "react";
import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import Pagination from "../components/Pagination";
import QuestionFilters from "../components/QuestionFilters";
import QuestionTable from "../components/QuestionTable";
import "../components/ScoreTable.css";
import { IconBook } from "../components/Icons";
import PanduanSoalModal from "../components/PanduanSoalModal";
import AiPromptModal from "../components/AiPromptModal";
import QuestionFormModal from "../components/QuestionFormModal";
import QuestionPreviewModal from "../components/QuestionPreviewModal";
import ImportDocumentModal from "../components/ImportDocumentModal";
import ImportImageButton from "../components/ImportImageButton";
import DuplicateScanner from "../components/DuplicateScanner";
import DifficultyCalibrationModal from "../components/DifficultyCalibrationModal";
import QuestionCoverageModal from "../components/QuestionCoverageModal";
import { OPTION_CODES, OPTION_CODES_MCMA, DIFFICULTIES } from "../data/questionConstants";
import { useQuestionManagement } from "../hooks/useQuestionManagement";

function QuestionManagement() {
  const {
    QUESTIONS_PER_PAGE,
    aiConsistencyWarning,
    aiError,
    aiForm,
    addOption,
    removeOption,
    aiGate,
    aiGeneratedNotice,
    aiGenerating,
    aiImageDescription,
    aiPrompt,
    aiPromptLoading,
    aiReplaceMode,
    aiStep,
    canDeleteQuestion,
    closeAiModal,
    closeModal,
    closePreviewModal,
    createEmptyAiForm,
    createEmptyForm,
    createdQuestionIdRef,
    currentPage,
    deletingId,
    difficultyFilter,
    editAiGate,
    editingQuestion,
    explanationFilter,
    filteredQuestions,
    form,
    getDifficultyLabel,
    getSubjectName,
    handleAiFormChange,
    handleAiGenerate,
    handleBackToAiForm,
    handleChange,
    handleCorrectAnswer,
    handleDelete,
    handleAutoTagBatch,
    autoTaggingBatch,
    autoTagBatchStatus,
    handleImageFileChange,
    handleImported,
    handleImportedFromImage,
    handleOptionTextChange,
    handleRemoveImageClick,
    handleShowPrompt,
    handleSubmit,
    hasActiveQuestionFilter,
    hasImageFilter,
    sourceFilter,
    setSourceFilter,
    imageGate,
    imagePreviewUrl,
    importGate,
    loadQuestions,
    loadSubjects,
    loading,
    onlyMine,
    openAddModal,
    openAiModal,
    openAiModalForEdit,
    openEditModal,
    openPreviewModal,
    paginatedQuestions,
    previewQuestion,
    questions,
    removeExistingImage,
    resetQuestionFilters,
    saving,
    search,
    selectedImageFile,
    setAiConsistencyWarning,
    setAiError,
    setAiForm,
    setAiGeneratedNotice,
    setAiGenerating,
    setAiImageDescription,
    setAiPrompt,
    setAiPromptLoading,
    setAiReplaceMode,
    setAiStep,
    setCurrentPage,
    setDeletingId,
    setDifficultyFilter,
    questionTypeFilter,
    setQuestionTypeFilter,
    setEditingQuestion,
    setExplanationFilter,
    setForm,
    setHasImageFilter,
    setImagePreviewUrl,
    setLoading,
    setOnlyMine,
    setPreviewQuestion,
    setQuestions,
    setRemoveExistingImage,
    setSaving,
    setSearch,
    setSelectedImageFile,
    setShowAdvancedFilter,
    setShowAiModal,
    setShowGuideModal,
    setShowImportModal,
    setShowModal,
    setStatusFilter,
    setSubjectFilter,
    setSubjects,
    setTotalQuestions,
    showAdvancedFilter,
    showAiModal,
    showGuideModal,
    showImportModal,
    showModal,
    statusFilter,
    subjectFilter,
    subjects,
    totalPages,
    totalQuestions,
    user,
    validateForm
  } = useQuestionManagement(OPTION_CODES, OPTION_CODES_MCMA, DIFFICULTIES);

  const [showDuplicateScanner, setShowDuplicateScanner] = React.useState(false);

  const [showCalibrationModal, setShowCalibrationModal] = React.useState(false);
  const [showCoverageModal, setShowCoverageModal] = React.useState(false);
  const [openActionMenu, setOpenActionMenu] = React.useState(null);
  const actionsContainerRef = React.useRef(null);

  React.useEffect(() => {
    if (!openActionMenu) {
      return undefined;
    }
    function handleOutsideClick(event) {
      if (
        actionsContainerRef.current &&
        !actionsContainerRef.current.contains(event.target)
      ) {
        setOpenActionMenu(null);
      }
    }
    function handleEscape(event) {
      if (event.key === "Escape") {
        setOpenActionMenu(null);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [openActionMenu]);

  return (
    <div className="app-layout">
      <Sidebar />

      <main className="main-content">
        <Header />

        <div className="content">
          {/* ============================================
              PAGE HEADER
              ============================================ */}

          <div className="page-header management-page-header">
            <div>
              <h1>Bank Soal</h1>

              <p>Kelola soal TKA Tryout</p>
            </div>

            <div className="management-page-actions" ref={actionsContainerRef}>
              <div className="management-action-dropdown">
                <button
                  type="button"
                  className="secondary-button"
                  aria-haspopup="menu"
                  aria-expanded={openActionMenu === "tools"}
                  onClick={() =>
                    setOpenActionMenu((prev) => (prev === "tools" ? null : "tools"))
                  }
                >
                  🛠️ Alat Bank Soal ▾
                </button>
                <div
                  className={
                    openActionMenu === "tools"
                      ? "management-action-menu is-open"
                      : "management-action-menu"
                  }
                  role="menu"
                >
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      setShowDuplicateScanner(true);
                    }}
                  >
                    🔍 Cari Soal Kembar
                  </button>
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      aiGate.run(handleAutoTagBatch);
                    }}
                    disabled={aiGate.checking || autoTaggingBatch}
                    title="Tandai otomatis Fase, Kelas, Materi, Sub Materi, dan Tingkat Kesulitan dengan AI"
                  >
                    {autoTaggingBatch
                      ? "Mengklasifikasikan..."
                      : "✨ Klasifikasi Otomatis (AI)"}
                  </button>
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      setShowCalibrationModal(true);
                    }}
                  >
                    📊 Kalibrasi &amp; Evaluasi Kesulitan
                  </button>
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      setShowCoverageModal(true);
                    }}
                  >
                    📚 Ringkasan &amp; Cakupan Materi
                  </button>
                </div>
              </div>

              <div className="management-action-dropdown">
                <button
                  type="button"
                  className="secondary-button"
                  aria-haspopup="menu"
                  aria-expanded={openActionMenu === "ai"}
                  onClick={() =>
                    setOpenActionMenu((prev) => (prev === "ai" ? null : "ai"))
                  }
                >
                  ✨ Tambah / Impor AI ▾
                </button>
                <div
                  className={
                    openActionMenu === "ai"
                      ? "management-action-menu is-open"
                      : "management-action-menu"
                  }
                  role="menu"
                >
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      aiGate.run(openAiModal);
                    }}
                    disabled={aiGate.checking}
                  >
                    {aiGate.checking ? "Mengecek AI..." : "✨ Buat Soal dengan AI"}
                  </button>
                  <button
                    type="button"
                    className="management-action-item"
                    role="menuitem"
                    onClick={() => {
                      setOpenActionMenu(null);
                      importGate.run(() => setShowImportModal(true));
                    }}
                    disabled={importGate.checking}
                  >
                    {importGate.checking
                      ? "Mengecek AI..."
                      : "📄 Import Teks Massal (Word/PDF)"}
                  </button>
                  <ImportImageButton
                    gate={imageGate}
                    subjects={subjects}
                    onImported={handleImportedFromImage}
                    buttonClassName="management-action-item"
                    onMenuSelect={() => setOpenActionMenu(null)}
                  />
                </div>
              </div>

              <button type="button" className="primary-button" onClick={openAddModal}>
                + Tambah Soal
              </button>
            </div>
          </div>

          {/* ============================================
              FILTER & TABLE CARD
              ============================================ */}

          <div className="score-card">
            <QuestionFilters
              search={search}
              setSearch={setSearch}
              subjectFilter={subjectFilter}
              setSubjectFilter={setSubjectFilter}
              subjects={subjects}
              showAdvancedFilter={showAdvancedFilter}
              setShowAdvancedFilter={setShowAdvancedFilter}
              difficultyFilter={difficultyFilter}
              setDifficultyFilter={setDifficultyFilter}
              questionTypeFilter={questionTypeFilter}
              setQuestionTypeFilter={setQuestionTypeFilter}
              statusFilter={statusFilter}
              setStatusFilter={setStatusFilter}
              explanationFilter={explanationFilter}
              setExplanationFilter={setExplanationFilter}
              hasImageFilter={hasImageFilter}
              setHasImageFilter={setHasImageFilter}
              sourceFilter={sourceFilter}
              setSourceFilter={setSourceFilter}
              DIFFICULTIES={DIFFICULTIES}
            />

            {autoTagBatchStatus && (
              <div className="loading-message" role="status" style={{ marginBottom: 12 }}>
                {autoTagBatchStatus}
              </div>
            )}

            {loading && questions.length === 0 && (
              <div className="loading-message">Memuat bank soal...</div>
            )}

            {/* Tabel TIDAK disembunyikan saat reload (setelah simpan/hapus/impor)
                selama sudah ada data -- supaya tidak berkedip & posisi scroll
                tidak hilang. Spinner cuma muncul saat pemuatan pertama. */}
            {(!loading || questions.length > 0) && (
              <>
                <div className="score-meta">
                  <div className="score-meta-left">
                    <span>{totalQuestions} soal</span>

                    {user && (
                      <button
                        type="button"
                        className={`filter-toggle${onlyMine ? " is-active" : ""}`}
                        onClick={() => setOnlyMine((prev) => !prev)}
                        aria-pressed={onlyMine}
                      >
                        Soal Saya
                      </button>
                    )}
                  </div>

                  {hasActiveQuestionFilter && (
                    <button type="button" className="score-reset" onClick={resetQuestionFilters}>
                      Reset filter
                    </button>
                  )}
                </div>

                {paginatedQuestions.length === 0 ? (
                  <div className="empty-message">
                    {hasActiveQuestionFilter
                      ? "Soal tidak ditemukan."
                      : "Belum ada soal."}
                  </div>
                ) : (
                  <QuestionTable
                    paginatedQuestions={paginatedQuestions}
                    getSubjectName={getSubjectName}
                    getDifficultyLabel={getDifficultyLabel}
                    openPreviewModal={openPreviewModal}
                    openEditModal={openEditModal}
                    canDeleteQuestion={canDeleteQuestion}
                    handleDelete={handleDelete}
                    deletingId={deletingId}
                  />
                )}

                <Pagination
                  currentPage={currentPage}
                  totalPages={totalPages}
                  totalItems={totalQuestions}
                  pageSize={QUESTIONS_PER_PAGE}
                  itemLabel="soal"
                  onPageChange={setCurrentPage}
                />
              </>
            )}
          </div>
        </div>
      </main>
      <QuestionFormModal
        showModal={showModal}
        closeModal={closeModal}
        editingQuestion={editingQuestion}
        openAiModalForEdit={openAiModalForEdit}
        handleSubmit={handleSubmit}
        saving={saving}
        aiConsistencyWarning={aiConsistencyWarning}
        aiGeneratedNotice={aiGeneratedNotice}
        form={form}
        handleChange={handleChange}
        subjects={subjects}
        DIFFICULTIES={DIFFICULTIES}
        aiImageDescription={aiImageDescription}
        imagePreviewUrl={imagePreviewUrl}
        removeExistingImage={removeExistingImage}
        handleImageFileChange={handleImageFileChange}
        handleRemoveImageClick={handleRemoveImageClick}
        handleOptionTextChange={handleOptionTextChange}
        handleCorrectAnswer={handleCorrectAnswer}
        addOption={addOption}
        removeOption={removeOption}
        IconBook={IconBook}
        setShowGuideModal={setShowGuideModal}
        editAiGate={editAiGate}
      />

      <AiPromptModal
        showAiModal={showAiModal}
        closeAiModal={closeAiModal}
        aiReplaceMode={aiReplaceMode}
        aiGenerating={aiGenerating}
        aiPromptLoading={aiPromptLoading}
        aiStep={aiStep}
        handleShowPrompt={handleShowPrompt}
        aiForm={aiForm}
        handleAiFormChange={handleAiFormChange}
        subjects={subjects}
        aiError={aiError}
        setShowGuideModal={setShowGuideModal}
        handleAiGenerate={handleAiGenerate}
        aiPrompt={aiPrompt}
        setAiPrompt={setAiPrompt}
        handleBackToAiForm={handleBackToAiForm}
      />

      {showImportModal && (
        <ImportDocumentModal
          subjects={subjects}
          onClose={() => setShowImportModal(false)}
          onImported={handleImported}
        />
      )}

      {previewQuestion && (
        <QuestionPreviewModal
          question={previewQuestion}
          subjectName={getSubjectName(previewQuestion.subject_id)}
          difficultyLabel={getDifficultyLabel(previewQuestion.difficulty)}
          onClose={closePreviewModal}
        />
      )}

      {showDuplicateScanner && (
        <DuplicateScanner onClose={() => {
            setShowDuplicateScanner(false);
            loadQuestions();
        }} />
      )}

      {showCalibrationModal && (
        <DifficultyCalibrationModal
          subjects={subjects}
          onClose={() => setShowCalibrationModal(false)}
          onApplied={() => loadQuestions()}
        />
      )}

      {showCoverageModal && (
        <QuestionCoverageModal
          subjects={subjects}
          initialSubjectId={subjectFilter}
          onlyMine={onlyMine}
          onClose={() => setShowCoverageModal(false)}
          onCreateAiForTopic={(prefill) => aiGate.run(() => openAiModal(prefill))}
        />
      )}

      {showGuideModal && <PanduanSoalModal onClose={() => setShowGuideModal(false)} />}
    </div>
  );
}

export default QuestionManagement;
