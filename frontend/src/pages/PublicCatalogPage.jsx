import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import { IconBook, IconGraduationCap, IconSearch } from "../components/Icons";
import { ROLES } from "../constants/roles";
import { POJOKBERKAH_LINKS } from "../constants/pojokberkahLinks";
import {
  clonePublicContent,
  getClonedCatalogSources,
  getPublicCatalog,
  previewPublicCatalogItem,
} from "../services/api";
import { formatDateTime } from "../utils/date";
import "./OrganizationManagement.css";
import "./PublicCatalogPage.css";

const FILTER_OPTIONS = [
  { value: "all", label: "Semua" },
  { value: "tryouts", label: "Paket Tryout" },
  { value: "practices", label: "Latihan Mandiri" },
];

const QUESTION_TYPE_LABELS = {
  MULTIPLE_CHOICE: "Pilihan Ganda",
  MCMA: "PG Kompleks",
  TRUE_FALSE: "Benar/Salah",
};

const DIFFICULTY_LABELS = {
  EASY: "Mudah",
  MEDIUM: "Sedang",
  HARD: "Sulit",
};

function PublicCatalogPage() {
  const { user } = useAuth();
  const isStaff = user?.role === ROLES.ADMIN || user?.role === ROLES.GURU;

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [contentType, setContentType] = useState("all");
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [clonedSources, setClonedSources] = useState({
    tryout_ids: [],
    practice_ids: [],
  });

  // State modal pratinjau & salin selektif
  const [previewTarget, setPreviewTarget] = useState(null);
  const [previewData, setPreviewData] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [selectedQuestionIds, setSelectedQuestionIds] = useState([]);
  const [saveQuestionsAsDraft, setSaveQuestionsAsDraft] = useState(true);
  const [targetMode, setTargetMode] = useState("PACKAGE");
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [cloning, setCloning] = useState(false);

  const fetchCatalog = useCallback(async (typeVal, searchVal) => {
    const res = await getPublicCatalog({
      contentType: typeVal,
      search: searchVal,
    });
    return Array.isArray(res?.items) ? res.items : [];
  }, []);

  useEffect(() => {
    let active = true;
    fetchCatalog(contentType, appliedSearch)
      .then((rows) => {
        if (active) setItems(rows);
      })
      .catch((err) => {
        if (active) toast.error(err.message || "Gagal memuat katalog publik.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [contentType, appliedSearch, fetchCatalog]);

  useEffect(() => {
    if (!isStaff) return;
    let active = true;
    getClonedCatalogSources()
      .then((res) => {
        if (active && res) {
          setClonedSources({
            tryout_ids: Array.isArray(res.tryout_ids) ? res.tryout_ids : [],
            practice_ids: Array.isArray(res.practice_ids) ? res.practice_ids : [],
          });
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [isStaff]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setLoading(true);
    setAppliedSearch(searchInput.trim());
  };

  const handleResetFilters = () => {
    setLoading(true);
    setContentType("all");
    setSearchInput("");
    setAppliedSearch("");
  };

  const handleOpenPreview = async (item) => {
    const endpointType = item.content_type === "TRYOUT" ? "tryouts" : "practices";
    setPreviewTarget({ ...item, endpointType });
    setPreviewData(null);
    setPreviewError("");
    setSelectedQuestionIds([]);
    setSaveQuestionsAsDraft(true);
    setTargetMode("PACKAGE");
    setAllowDuplicate(false);
    setPreviewLoading(true);

    try {
      const data = await previewPublicCatalogItem(endpointType, item.id);
      setPreviewData(data);
      const allQuestions = Array.isArray(data?.questions) ? data.questions : [];
      const unclonedIds = allQuestions
        .filter((q) => !q.already_cloned)
        .map((q) => q.id);
      setSelectedQuestionIds(
        unclonedIds.length > 0 ? unclonedIds : allQuestions.map((q) => q.id)
      );
    } catch (err) {
      setPreviewError(err.message || "Gagal memuat pratinjau soal.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleClosePreview = () => {
    if (cloning) return;
    setPreviewTarget(null);
    setPreviewData(null);
    setPreviewError("");
    setSelectedQuestionIds([]);
  };

  const toggleQuestionSelection = (qid) => {
    setSelectedQuestionIds((prev) =>
      prev.includes(qid) ? prev.filter((id) => id !== qid) : [...prev, qid]
    );
  };

  const handleSelectAllQuestions = () => {
    const allIds = Array.isArray(previewData?.questions)
      ? previewData.questions.map((q) => q.id)
      : [];
    setSelectedQuestionIds(allIds);
  };

  const handleClearSelection = () => {
    setSelectedQuestionIds([]);
  };

  const handleConfirmClone = async () => {
    if (!previewTarget || selectedQuestionIds.length === 0) return;
    setCloning(true);
    try {
      const res = await clonePublicContent(
        previewTarget.endpointType,
        previewTarget.id,
        {
          question_ids: selectedQuestionIds,
          save_questions_as_draft: saveQuestionsAsDraft,
          target_mode: targetMode,
          allow_duplicate: allowDuplicate,
        }
      );
      const count = res?.cloned_questions ?? selectedQuestionIds.length;
      const statusHint = saveQuestionsAsDraft
        ? "Soal disimpan sebagai draf (Nonaktif) dengan kode soal baru di Bank Soal."
        : "Soal langsung aktif dengan kode soal baru di Bank Soal organisasi Anda.";
      const modeHint =
        targetMode === "BANK_ONLY"
          ? `${count} soal dari "${previewTarget.title}" berhasil disalin langsung ke Bank Soal.`
          : `"${previewTarget.title}" (${count} soal) berhasil disalin sebagai draf paket.`;
      toast.success(`${modeHint} ${statusHint}`);
      if (targetMode === "PACKAGE") {
        setClonedSources((prev) => {
          const field =
            previewTarget.content_type === "TRYOUT" ? "tryout_ids" : "practice_ids";
          if (prev[field].includes(previewTarget.id)) return prev;
          return { ...prev, [field]: [...prev[field], previewTarget.id] };
        });
      }
      setPreviewTarget(null);
      setPreviewData(null);
    } catch (err) {
      toast.error(err.message || "Gagal menyalin paket.");
    } finally {
      setCloning(false);
    }
  };

  const hasActiveFilter = contentType !== "all" || Boolean(appliedSearch);
  const previewQuestions = Array.isArray(previewData?.questions)
    ? previewData.questions
    : [];
  const allSelected =
    previewQuestions.length > 0 &&
    selectedQuestionIds.length === previewQuestions.length;

  const innerContent = (
    <div className="org-page">
      {!user && (
        <header className="catalog-topbar">
          <Link to="/login" className="catalog-brand-inline">
            <span className="catalog-brand-badge" aria-hidden="true">
              <IconGraduationCap size={18} />
            </span>
            <span>TKA Tryout</span>
          </Link>

          <div className="catalog-topbar-actions">
            <Link to="/login" className="catalog-btn-outline">
              Masuk
            </Link>
            <Link to="/register" className="catalog-btn-primary">
              Daftar Akun
            </Link>
          </div>
        </header>
      )}

      <div className="page-header">
        <div>
          <h1>Katalog Tryout &amp; Latihan Publik</h1>
          <p className="page-subtitle">
            Paket latihan dan tryout terbuka yang telah ditinjau untuk belajar
            mandiri atau dipilih dan disalin ke bank organisasi.{" "}
            <a
              className="org-inline-link"
              href={POJOKBERKAH_LINKS.helpPublicUser}
              target="_blank"
              rel="noopener noreferrer"
            >
              Panduan pengguna umum
            </a>
          </p>
        </div>
      </div>

      <section className="dashboard-card org-card">
        <div className="catalog-toolbar">
          <div className="catalog-pills" role="group" aria-label="Filter tipe paket">
            {FILTER_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={`catalog-pill ${contentType === opt.value ? "is-active" : ""}`}
                onClick={() => {
                  setLoading(true);
                  setContentType(opt.value);
                }}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearchSubmit} className="catalog-search-form">
            <div className="catalog-search-box">
              <span className="catalog-search-icon" aria-hidden="true">
                <IconSearch size={15} />
              </span>
              <input
                type="search"
                className="catalog-search-input"
                aria-label="Cari judul paket"
                placeholder="Cari judul tryout atau latihan..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <button type="submit" className="catalog-search-btn">
              Cari
            </button>
          </form>
        </div>
      </section>

      {loading ? (
        <div className="dashboard-card org-card">Memuat katalog publik...</div>
      ) : items.length === 0 ? (
        <div className="dashboard-card org-card">
          <div className="org-empty-state">
            <span className="org-empty-icon" aria-hidden="true">
              <IconBook size={18} />
            </span>
            <p className="org-empty-title">
              {hasActiveFilter
                ? "Paket tidak ditemukan"
                : "Belum ada paket publik"}
            </p>
            <p className="org-muted">
              {hasActiveFilter
                ? "Coba ubah kata kunci pencarian atau tampilkan semua tipe paket."
                : "Paket tryout dan latihan yang diterbitkan ke katalog publik akan tampil di sini."}
            </p>
            {hasActiveFilter && (
              <button
                type="button"
                className="secondary-button org-btn-sm"
                onClick={handleResetFilters}
              >
                Reset Filter
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="catalog-grid">
          {items.map((item) => {
            const isTryout = item.content_type === "TRYOUT";
            const endpointType = isTryout ? "tryouts" : "practices";
            const key = `${endpointType}-${item.id}`;
            const isOwnOrg = Boolean(
              isStaff &&
                user?.organization_id &&
                item.organization_id &&
                Number(item.organization_id) === Number(user.organization_id)
            );
            const isAlreadyCloned = Boolean(
              isStaff &&
                !isOwnOrg &&
                (isTryout
                  ? clonedSources.tryout_ids.includes(item.id)
                  : clonedSources.practice_ids.includes(item.id))
            );
            return (
              <article key={key} className="catalog-card">
                <div className="catalog-card-top">
                  <div className="catalog-card-head">
                    <h2 className="catalog-card-title">{item.title}</h2>
                    <span
                      className={`catalog-type-badge ${
                        isTryout ? "is-tryout" : "is-practice"
                      }`}
                    >
                      {isTryout ? "Tryout" : "Latihan"}
                    </span>
                  </div>

                  <div className="catalog-meta">
                    <span>{item.subject_name}</span>
                    <span>{item.total_questions} soal</span>
                    {item.duration_minutes && <span>{item.duration_minutes} menit</span>}
                    <span>{formatDateTime(item.created_at)}</span>
                  </div>

                  {item.description && (
                    <p className="catalog-desc">{item.description}</p>
                  )}
                </div>

                <div className="catalog-card-foot">
                  <span className="catalog-author">
                    Oleh {item.organization_name}
                    {isOwnOrg && (
                      <span className="catalog-own-badge">Milik Anda</span>
                    )}
                    {isAlreadyCloned && (
                      <span className="catalog-cloned-badge">Sudah Disalin</span>
                    )}
                  </span>

                  {isStaff ? (
                    isOwnOrg ? (
                      <Link
                        to={isTryout ? "/tryouts" : "/practices"}
                        className="catalog-btn-outline is-sm"
                      >
                        Kelola Paket
                      </Link>
                    ) : (
                      <button
                        type="button"
                        className="catalog-btn-primary is-sm"
                        onClick={() => handleOpenPreview(item)}
                      >
                        Pratinjau &amp; Salin
                      </button>
                    )
                  ) : user?.role === ROLES.SISWA ? (
                    <Link
                      to={isTryout ? "/student/tryouts" : "/student/practices"}
                      className="catalog-btn-primary is-sm"
                    >
                      Kerjakan Paket
                    </Link>
                  ) : !user ? (
                    <Link to="/register" className="catalog-btn-outline is-sm">
                      Daftar untuk Mengerjakan
                    </Link>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}

      {previewTarget && (
        <div
          className="modal-overlay"
          role="dialog"
          aria-modal="true"
          aria-labelledby="catalog-preview-title"
          onClick={(e) => {
            if (e.target === e.currentTarget) handleClosePreview();
          }}
        >
          <div className="modal catalog-preview-modal">
            <div className="modal-header">
              <h2 id="catalog-preview-title">
                Pratinjau &amp; Pilih Soal: {previewTarget.title}
              </h2>
              <p>
                {previewTarget.subject_name} • Oleh {previewTarget.organization_name}
              </p>
            </div>

            <div className="modal-content catalog-preview-content">
              {previewLoading ? (
                <p className="org-muted">Memuat daftar soal paket...</p>
              ) : previewError ? (
                <p className="catalog-preview-error">{previewError}</p>
              ) : previewQuestions.length === 0 ? (
                <p className="org-muted">Paket ini belum memiliki soal.</p>
              ) : (
                <>
                  <div className="catalog-preview-bar">
                    <span className="catalog-preview-count">
                      <strong>{selectedQuestionIds.length}</strong> dari{" "}
                      <strong>{previewQuestions.length}</strong> soal dipilih
                    </span>
                    <div className="org-actions-inline">
                      <button
                        type="button"
                        className="secondary-button org-btn-sm"
                        disabled={allSelected || cloning}
                        onClick={handleSelectAllQuestions}
                      >
                        Pilih Semua
                      </button>
                      <button
                        type="button"
                        className="secondary-button org-btn-sm"
                        disabled={selectedQuestionIds.length === 0 || cloning}
                        onClick={handleClearSelection}
                      >
                        Hapus Pilihan
                      </button>
                    </div>
                  </div>

                  <div className="catalog-preview-list">
                    {previewQuestions.map((q) => {
                      const checked = selectedQuestionIds.includes(q.id);
                      const typeLabel =
                        QUESTION_TYPE_LABELS[q.question_type] || q.question_type;
                      const diffLabel =
                        DIFFICULTY_LABELS[q.difficulty] || q.difficulty;
                      return (
                        <label
                          key={q.id}
                          className={`catalog-preview-item ${
                            checked ? "is-selected" : ""
                          }`}
                        >
                          <input
                            type="checkbox"
                            className="catalog-preview-checkbox"
                            checked={checked}
                            disabled={cloning}
                            onChange={() => toggleQuestionSelection(q.id)}
                          />
                          <div className="catalog-preview-body">
                            <div className="catalog-preview-meta">
                              <span className="catalog-preview-num">
                                Soal #{q.question_number}
                              </span>
                              <span>{typeLabel}</span>
                              {diffLabel && <span>{diffLabel}</span>}
                              {q.materi && <span>{q.materi}</span>}
                              {q.has_image && (
                                <span className="catalog-preview-img-tag">
                                  Bergambar
                                </span>
                              )}
                              {q.already_cloned && (
                                <span className="catalog-cloned-badge">
                                  Sudah di Bank Soal
                                </span>
                              )}
                            </div>

                            {q.stimulus_text && (
                              <p className="catalog-preview-stimulus">
                                {q.stimulus_text}
                              </p>
                            )}
                            <p className="catalog-preview-qtext">
                              {q.question_text}
                            </p>

                            {Array.isArray(q.options) && q.options.length > 0 && (
                              <ul className="catalog-preview-options">
                                {q.options.map((opt) => (
                                  <li key={opt.option_code}>
                                    <strong>{opt.option_code}.</strong>{" "}
                                    {opt.option_text}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        </label>
                      );
                    })}
                  </div>

                  <div className="catalog-mode-box" role="radiogroup" aria-label="Tujuan salinan">
                    <span className="catalog-mode-title">Tujuan Salin</span>
                    <label className="catalog-mode-choice">
                      <input
                        type="radio"
                        name="catalog-target-mode"
                        value="PACKAGE"
                        checked={targetMode === "PACKAGE"}
                        disabled={cloning}
                        onChange={() => setTargetMode("PACKAGE")}
                      />
                      <span>
                        <strong>Paket Draf + Soal di Bank Soal</strong>
                        <small>
                          Membuat salinan paket berstatus Draf beserta soal-soal terpilih (semua soal mendapat kode unik baru).
                        </small>
                      </span>
                    </label>
                    <label className="catalog-mode-choice">
                      <input
                        type="radio"
                        name="catalog-target-mode"
                        value="BANK_ONLY"
                        checked={targetMode === "BANK_ONLY"}
                        disabled={cloning}
                        onChange={() => setTargetMode("BANK_ONLY")}
                      />
                      <span>
                        <strong>Hanya ke Bank Soal (tanpa membuat paket draf)</strong>
                        <small>
                          Soal langsung masuk Bank Soal dengan kode baru tanpa terikat paket mana pun, bebas diedit atau dihapus kapan saja.
                        </small>
                      </span>
                    </label>
                  </div>

                  {previewData?.already_cloned && targetMode === "PACKAGE" && (
                    <label className="catalog-dup-warning">
                      <input
                        type="checkbox"
                        checked={allowDuplicate}
                        disabled={cloning}
                        onChange={(e) => setAllowDuplicate(e.target.checked)}
                      />
                      <span>
                        <strong>Paket ini sudah pernah disalin ke organisasi Anda.</strong>
                        <small>
                          Centang jika tetap ingin membuat salinan paket baru (semua soal akan diberi kode unik baru agar tidak bentrok), atau pilih tujuan "Hanya ke Bank Soal".
                        </small>
                      </span>
                    </label>
                  )}

                  <label className="catalog-draft-option">
                    <input
                      type="checkbox"
                      checked={saveQuestionsAsDraft}
                      disabled={cloning}
                      onChange={(e) => setSaveQuestionsAsDraft(e.target.checked)}
                    />
                    <span>
                      <strong>
                        Simpan soal sebagai Draf (Nonaktif) untuk direview dulu
                      </strong>
                      <small>
                        Jika dicentang, soal yang disalin masuk Bank Soal dengan status
                        Nonaktif agar bisa dicek dan diaktifkan satu per satu.
                      </small>
                    </span>
                  </label>
                </>
              )}
            </div>

            <div className="modal-footer">
              <button
                type="button"
                className="secondary-button"
                disabled={cloning}
                onClick={handleClosePreview}
              >
                Batal
              </button>
              <button
                type="button"
                className="primary-button"
                disabled={
                  previewLoading ||
                  Boolean(previewError) ||
                  selectedQuestionIds.length === 0 ||
                  (Boolean(previewData?.already_cloned) &&
                    targetMode === "PACKAGE" &&
                    !allowDuplicate) ||
                  cloning
                }
                onClick={handleConfirmClone}
              >
                {cloning
                  ? "Menyalin..."
                  : `Salin ${selectedQuestionIds.length} Soal Terpilih`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );

  if (!user) {
    return (
      <main className="public-doc-page">
        <div className="catalog-shell">
          {innerContent}

          <section
            className="catalog-school-card"
            aria-label="Pendaftaran sekolah atau lembaga"
          >
            <div className="catalog-school-copy">
              <strong className="catalog-school-title">
                Untuk Sekolah &amp; Lembaga
              </strong>
              <p className="catalog-school-desc">
                Kelola kelas, bank soal, dan tryout mandiri untuk sekolah Anda.
              </p>
            </div>
            <Link to="/daftar-organisasi" className="catalog-btn-outline">
              Daftarkan Sekolah
            </Link>
          </section>

          <footer className="catalog-footer-links" aria-label="Tautan informasi">
            <a
              href={POJOKBERKAH_LINKS.home}
              target="_blank"
              rel="noopener noreferrer"
            >
              Tentang aplikasi
            </a>
            <a
              href={POJOKBERKAH_LINKS.help}
              target="_blank"
              rel="noopener noreferrer"
            >
              Bantuan
            </a>
            <a
              href={POJOKBERKAH_LINKS.terms}
              target="_blank"
              rel="noopener noreferrer"
            >
              Syarat
            </a>
            <a
              href={POJOKBERKAH_LINKS.privacy}
              target="_blank"
              rel="noopener noreferrer"
            >
              Privasi
            </a>
          </footer>
        </div>
      </main>
    );
  }

  return innerContent;
}

export default PublicCatalogPage;
