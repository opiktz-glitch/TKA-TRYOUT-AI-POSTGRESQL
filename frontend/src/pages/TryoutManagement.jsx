import React from "react";
import TryoutTable from "../components/TryoutTable";
import TryoutFormWizardModal from "../components/TryoutFormWizardModal";
import TryoutReviewModal from "../components/TryoutReviewModal";
import LeaderboardModal from "../components/LeaderboardModal";
import ItemAnalysisModal from "../components/ItemAnalysisModal";
import TryoutLiveMonitorModal from "../components/TryoutLiveMonitorModal";
import SubmitPublicModal from "../components/SubmitPublicModal";
import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import "../components/ScoreTable.css";
import "../components/TryoutWizard.css";
import { useTryoutManagement } from "../hooks/useTryoutManagement";

const DIFFICULTIES = [
  { value: "EASY", label: "Mudah" },
  { value: "MEDIUM", label: "Sedang" },
  { value: "HARD", label: "Sulit" },
];

function TryoutManagement() {
  const [leaderboardTryoutId, setLeaderboardTryoutId] = React.useState(null);
  const [leaderboardTitle, setLeaderboardTitle] = React.useState("");

  const [analysisTryoutId, setAnalysisTryoutId] = React.useState(null);
  const [analysisTitle, setAnalysisTitle] = React.useState("");

  const [monitorTryoutId, setMonitorTryoutId] = React.useState(null);
  const [monitorTitle, setMonitorTitle] = React.useState("");
  const [publicSubmitTryout, setPublicSubmitTryout] = React.useState(null);

  const {
    user,
    defaultBankScope,
    tryouts,
    subjects,
    search,
    setSearch,
    subjectFilter,
    setSubjectFilter,
    statusFilter,
    setStatusFilter,
    onlyMine,
    setOnlyMine,
    currentPage,
    setCurrentPage,
    TRYOUTS_PER_PAGE,
    loading,
    deletingId,
    showModal,
    wizardStep,
    editingTryout,
    saving,
    form,
    setForm,
    bulkPoints,
    setBulkPoints,
    showReviewModal,
    hasActiveTryoutFilter,
    filteredTryouts,
    totalPages,
    paginatedTryouts,
    totalPoints,
    difficultyBreakdown,
    getSubjectName,
    getDifficultyLabel,
    resetTryoutFilters,
    openModal,
    closeModal,
    goToStep,
    handleChange,
    applyBulkPoints,
    openEditModal,
    openReviewModal,
    closeReviewModal,
    handleSubmit,
    handleDelete,
    handlePrintReview,
    loadingReview,
    reviewData,
    reviewTab,
    setReviewTab
  } = useTryoutManagement(DIFFICULTIES);

  return (
    <div className="app-layout">
      <Sidebar />

      <main className="main-content">
        <Header />

        <div className="content">
          {/* =================================================
              PAGE HEADER
          ================================================= */}

          <div className="page-header management-page-header">
            <div>
              <h1>Paket Tryout</h1>
              <p>Kelola paket tryout TKA</p>
            </div>

            <button type="button" className="primary-button" onClick={openModal}>
              + Tambah Tryout
            </button>
          </div>

          <TryoutTable
            search={search} setSearch={setSearch}
            subjectFilter={subjectFilter} setSubjectFilter={setSubjectFilter} subjects={subjects}
            statusFilter={statusFilter} setStatusFilter={setStatusFilter}
            loading={loading} showModal={showModal}
            filteredTryouts={filteredTryouts} user={user} onlyMine={onlyMine} setOnlyMine={setOnlyMine}
            hasActiveTryoutFilter={hasActiveTryoutFilter} resetTryoutFilters={resetTryoutFilters}
            paginatedTryouts={paginatedTryouts} getSubjectName={getSubjectName}
            openEditModal={openEditModal} openReviewModal={openReviewModal} handleDelete={handleDelete} deletingId={deletingId}
            openLeaderboardModal={(tryout) => {
              setLeaderboardTryoutId(tryout.id);
              setLeaderboardTitle(tryout.title);
            }}
            openAnalysisModal={(tryout) => {
              setAnalysisTryoutId(tryout.id);
              setAnalysisTitle(tryout.title);
            }}
            openMonitorModal={(tryout) => {
              setMonitorTryoutId(tryout.id);
              setMonitorTitle(tryout.title);
            }}
            openSubmitPublicModal={(tryout) => setPublicSubmitTryout(tryout)}
            currentPage={currentPage} totalPages={totalPages} TRYOUTS_PER_PAGE={TRYOUTS_PER_PAGE} setCurrentPage={setCurrentPage}
          />
        </div>
      </main>

      <TryoutFormWizardModal
        showModal={showModal}
        closeModal={closeModal}
        wizardStep={wizardStep}
        goToStep={goToStep}
        editingTryout={editingTryout}
        saving={saving}
        form={form}
        handleChange={handleChange}
        setForm={setForm}
        handleSubmit={handleSubmit}
        subjects={subjects}
        totalPoints={totalPoints}
        difficultyBreakdown={difficultyBreakdown}
        getSubjectName={getSubjectName}
        getDifficultyLabel={getDifficultyLabel}
        bulkPoints={bulkPoints}
        setBulkPoints={setBulkPoints}
        applyBulkPoints={applyBulkPoints}
        DIFFICULTIES={DIFFICULTIES}
        defaultBankScope={defaultBankScope}
      />

      <TryoutReviewModal
        showReviewModal={showReviewModal}
        closeReviewModal={closeReviewModal}
        handlePrintReview={handlePrintReview}
        loadingReview={loadingReview}
        reviewData={reviewData}
        reviewTab={reviewTab}
        setReviewTab={setReviewTab}
      />

      {leaderboardTryoutId && (
        <LeaderboardModal
          tryoutId={leaderboardTryoutId}
          title={leaderboardTitle}
          onClose={() => setLeaderboardTryoutId(null)}
          currentUserId={user?.id}
          currentUserRole={user?.role}
        />
      )}

      {analysisTryoutId && (
        <ItemAnalysisModal
          tryoutId={analysisTryoutId}
          title={analysisTitle}
          onClose={() => setAnalysisTryoutId(null)}
        />
      )}

      {publicSubmitTryout && (
        <SubmitPublicModal
          item={publicSubmitTryout}
          contentType="tryouts"
          isSuperAdmin={Boolean(user?.is_super_admin)}
          onClose={() => setPublicSubmitTryout(null)}
        />
      )}

      {monitorTryoutId && (
        <TryoutLiveMonitorModal
          tryoutId={monitorTryoutId}
          title={monitorTitle}
          onClose={() => setMonitorTryoutId(null)}
        />
      )}
    </div>
  );
}

export default TryoutManagement;