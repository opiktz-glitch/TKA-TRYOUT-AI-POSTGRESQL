import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";

import StatCard from "../components/StatCard";
import Pagination from "../components/Pagination";
import "../components/ScoreTable.css";

import {
  IconBarChart,
  IconCheck,
  IconClipboard,
  IconClock,
  IconHistory,
  IconRefresh,
  IconSearch,
  IconTarget,
  IconTrophy,
} from "../components/Icons";

import {
  getSubjects,
  getStudentTryouts,
  startStudentTryout,
  getMyProfile,
} from "../services/api";

import LeaderboardModal from "../components/LeaderboardModal";
import { formatDateTime } from "../utils/date";

// =====================================================
// DIFFICULTY
// =====================================================

const DIFFICULTIES = [
  {
    value: "EASY",
    label: "Mudah",
  },
  {
    value: "MEDIUM",
    label: "Sedang",
  },
  {
    value: "HARD",
    label: "Sulit",
  },
];

const TRYOUTS_PER_PAGE = 10;

// =====================================================
// COMPONENT
//
// UI-nya disamakan dengan pola "Nilai" / Riwayat & Hasil
// (lihat components/ScoreTable.css & pages/StudentHistory.jsx):
// stat-grid ringkasan + score-card berisi toolbar cari &
// filter + tabel score-table + Pagination. Kolomnya sendiri
// tetap spesifik untuk daftar tryout (bukan skor), mengikuti
// preseden pages/TryoutManagement.jsx yang juga memakai
// class score-* langsung tanpa lewat komponen ScoreTable.
// =====================================================

function StudentTryoutList() {
  const navigate = useNavigate();

  // =====================================================
  // DATA
  // =====================================================

  const [tryouts, setTryouts] = useState([]);
  const [subjects, setSubjects] = useState([]);

  // =====================================================
  // UI STATE
  // =====================================================

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [startingId, setStartingId] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [profile, setProfile] = useState(null);

  const [leaderboardTryoutId, setLeaderboardTryoutId] = useState(null);
  const [leaderboardTitle, setLeaderboardTitle] = useState("");
  const [pinModalTryout, setPinModalTryout] = useState(null);
  const [pinInput, setPinInput] = useState("");
  const [pinError, setPinError] = useState("");

  // =====================================================
  // FILTER
  // =====================================================

  const [search, setSearch] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [difficultyFilter, setDifficultyFilter] = useState("");
  const [gradeFilter, setGradeFilter] = useState("");

  // =====================================================
  // LOAD DATA
  // =====================================================

  const loadData = useCallback(async () => {
    try {
      setLoading(true);

      const [tryoutData, subjectData, profileData] = await Promise.all([
        getStudentTryouts(),
        getSubjects(),
        getMyProfile(),
      ]);

      setProfile(profileData);

      // -------------------------------------------------
      // TRYOUT
      // -------------------------------------------------

      if (Array.isArray(tryoutData)) {
        setTryouts(tryoutData);
      } else if (Array.isArray(tryoutData?.tryouts)) {
        setTryouts(tryoutData.tryouts);
      } else {
        setTryouts([]);
      }

      // -------------------------------------------------
      // SUBJECT
      // -------------------------------------------------

      if (Array.isArray(subjectData)) {
        setSubjects(subjectData);
      } else {
        setSubjects([]);
      }
    } catch (err) {
      console.error("LOAD STUDENT TRYOUT ERROR:", err);
      toast.error(err.message || "Gagal mengambil daftar tryout", { id: "load-student-tryouts" });
    } finally {
      setLoading(false);
    }
  }, []);

  // =====================================================
  // LOAD AWAL
  // =====================================================

  useEffect(() => {
    loadData();
  }, [loadData]);

  // =====================================================
  // MANUAL REFRESH
  // =====================================================

  async function handleRefresh() {
    setRefreshing(true);
    await loadData();
    setRefreshing(false);
  }

  // =====================================================
  // GET SUBJECT NAME
  // =====================================================

  function getSubjectName(subjectId) {
    const subject = subjects.find(
      (item) => Number(item.id) === Number(subjectId)
    );

    return subject ? subject.name : "-";
  }

  // =====================================================
  // GET DIFFICULTY LABEL
  // =====================================================

  function getDifficultyLabel(difficulty) {
    const item = DIFFICULTIES.find(
      (difficultyItem) => difficultyItem.value === difficulty
    );

    return item ? item.label : difficulty || "-";
  }

  // =====================================================
  // FILTER TRYOUT
  // =====================================================

  const availableGrades = useMemo(
    () =>
      Array.from(
        new Set(tryouts.map((t) => (t.grade || "").trim()).filter(Boolean))
      ).sort(),
    [tryouts]
  );

  const filteredTryouts = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    return tryouts.filter((tryout) => {
      const subjectName = getSubjectName(tryout.subject_id).toLowerCase();
      const title = (tryout.title || "").toLowerCase();
      const description = (tryout.description || "").toLowerCase();
      const gradeText = (tryout.grade || "").toLowerCase();

      const matchesSearch =
        !keyword ||
        title.includes(keyword) ||
        description.includes(keyword) ||
        subjectName.includes(keyword) ||
        gradeText.includes(keyword);

      const matchesSubject =
        !subjectFilter || String(tryout.subject_id) === String(subjectFilter);

      const matchesDifficulty =
        !difficultyFilter || tryout.difficulty === difficultyFilter;

      const matchesGrade =
        !gradeFilter || (tryout.grade || "").trim() === gradeFilter;

      return matchesSearch && matchesSubject && matchesDifficulty && matchesGrade;
    });
  }, [tryouts, subjects, search, subjectFilter, difficultyFilter, gradeFilter]);

  const hasActiveFilter = Boolean(
    search.trim() || subjectFilter || difficultyFilter || gradeFilter
  );

  function resetFilters() {
    setSearch("");
    setSubjectFilter("");
    setDifficultyFilter("");
    setGradeFilter("");
  }

  // Filter berubah -> kembali ke halaman 1.
  const resetKey = [search.trim(), subjectFilter, difficultyFilter, gradeFilter].join("|");
  const [lastResetKey, setLastResetKey] = useState(resetKey);

  if (lastResetKey !== resetKey) {
    setLastResetKey(resetKey);
    setCurrentPage(1);
  }

  const totalPages = Math.max(
    1,
    Math.ceil(filteredTryouts.length / TRYOUTS_PER_PAGE)
  );

  const paginatedTryouts = useMemo(() => {
    const page = Math.min(currentPage, totalPages);
    const start = (page - 1) * TRYOUTS_PER_PAGE;

    return filteredTryouts.slice(start, start + TRYOUTS_PER_PAGE);
  }, [filteredTryouts, currentPage, totalPages]);

  // =====================================================
  // RINGKASAN
  // =====================================================

  const summary = useMemo(() => {
    const totalTryouts = tryouts.length;
    const activeCount = tryouts.filter((t) => t.is_active).length;

    const totalSubjects = new Set(
      tryouts.map((t) => t.subject_id).filter((id) => id !== null && id !== undefined)
    ).size;

    const totalQuestions = tryouts.reduce(
      (sum, t) => sum + (t.total_questions || 0),
      0
    );

    return {
      totalTryouts,
      activeCount,
      totalSubjects,
      totalQuestions,
    };
  }, [tryouts]);

  // =====================================================
  // START TRYOUT
  // =====================================================

  async function executeStartTryout(tryout, accessCode = null) {
    try {
      setStartingId(tryout.id);
      const result = await startStudentTryout(tryout.id, accessCode);
      if (!result?.attempt_id) {
        throw new Error("Server tidak mengembalikan attempt_id.");
      }
      setPinModalTryout(null);
      setPinInput("");
      setPinError("");
      navigate(`/student/attempt/${result.attempt_id}`);
    } catch (err) {
      console.error("START STUDENT TRYOUT ERROR:", err);
      const msg = err.message || "Gagal memulai tryout";
      if (pinModalTryout) {
        setPinError(msg);
      } else {
        toast.error(msg);
      }
    } finally {
      setStartingId(null);
    }
  }

  async function handleStartTryout(tryout) {
    const isResuming = tryout.attempt_status === "IN_PROGRESS";
    if (tryout.requires_access_code && !isResuming) {
      setPinModalTryout(tryout);
      setPinInput("");
      setPinError("");
      return;
    }

    const confirmed = window.confirm(
      `Apakah Anda siap mengerjakan tryout "${tryout.title}"?`
    );

    if (!confirmed) {
      return;
    }

    await executeStartTryout(tryout);
  }

  async function handlePinSubmit(event) {
    event.preventDefault();
    if (!pinModalTryout) return;
    if (!pinInput.trim()) {
      setPinError("PIN / Token wajib diisi.");
      return;
    }
    setPinError("");
    await executeStartTryout(pinModalTryout, pinInput.trim());
  }

  // =====================================================
  // RENDER
  // =====================================================

  return (
    <>
      {/* =================================================
          PAGE HEADER
      ================================================= */}

      <div className="page-header">
        <div>
          <h1>Daftar Tryout</h1>
          <p>Pilih paket tryout yang ingin Anda kerjakan.</p>
        </div>
        <button
          className="secondary-button"
          onClick={() => navigate("/student/history")}
          title="Lihat riwayat & hasil tryout"
        >
          <IconHistory size={15} />
          Riwayat Saya
        </button>
      </div>

      {/* =================================================
          RINGKASAN
      ================================================= */}

      <div className="stat-grid">
        <StatCard
          icon={<IconClipboard />}
          title="Total Tryout"
          value={summary.totalTryouts}
          description="Tersedia untuk dikerjakan"
        />

        <StatCard
          icon={<IconCheck />}
          title="Aktif"
          value={summary.activeCount}
          description="Bisa langsung dikerjakan"
        />

        <StatCard
          icon={<IconBarChart />}
          title="Mata Pelajaran"
          value={summary.totalSubjects}
          description="Tercakup dalam daftar"
        />

        <StatCard
          icon={<IconTarget />}
          title="Total Soal"
          value={summary.totalQuestions}
          description="Dari semua tryout"
        />
      </div>

      {/* =================================================
          TABLE CARD & FILTER
      ================================================= */}

      <div className="score-card">

        <div className="score-toolbar">
          <label className="score-search">
            <IconSearch size={16} />
            <input
              type="text"
              placeholder="Cari judul tryout..."
              aria-label="Cari tryout"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>

          <select
            className={`score-select${subjectFilter ? " is-active" : ""}`}
            aria-label="Filter mata pelajaran"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
          >
            <option value="">Semua Mapel</option>
            {subjects
              .filter((subject) => subject.is_active)
              .map((subject) => (
                <option key={subject.id} value={subject.id}>
                  {subject.name}
                </option>
              ))}
          </select>

          <select
            className={`score-select${difficultyFilter ? " is-active" : ""}`}
            aria-label="Filter tingkat kesulitan"
            value={difficultyFilter}
            onChange={(e) => setDifficultyFilter(e.target.value)}
          >
            <option value="">Semua Tingkat Kesulitan</option>
            {DIFFICULTIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>

          {availableGrades.length > 0 && (
            <select
              className={`score-select${gradeFilter ? " is-active" : ""}`}
              aria-label="Filter kelas"
              value={gradeFilter}
              onChange={(e) => setGradeFilter(e.target.value)}
            >
              <option value="">Semua Kelas</option>
              {availableGrades.map((grade) => (
                <option key={grade} value={grade}>
                  Kelas {grade}
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            className="secondary-button"
            onClick={handleRefresh}
            disabled={loading || refreshing}
            title="Perbarui daftar tryout"
            style={{ marginLeft: "auto", gap: "6px" }}
          >
            <IconRefresh
              size={15}
              style={refreshing ? { animation: "status-spin 0.8s linear infinite" } : undefined}
            />
            {refreshing ? "Memperbarui..." : "Refresh"}
          </button>
        </div>

        {loading && (
          <div className="loading-message">Memuat daftar tryout...</div>
        )}

        {!loading && (
          <>
            <div className="score-meta">
              <div className="score-meta-left">
                <span>{filteredTryouts.length} tryout</span>
              </div>

              {hasActiveFilter && (
                <button type="button" className="score-reset" onClick={resetFilters}>
                  Reset filter
                </button>
              )}
            </div>

            {filteredTryouts.length === 0 ? (
              <div className="empty-message">
                {hasActiveFilter
                  ? "Tryout tidak ditemukan."
                  : "Belum ada tryout yang tersedia."}
              </div>
            ) : (
              <div className="table-container">
                <table className="score-table">
                  <colgroup>
                    <col style={{ width: "32%" }} />
                    <col style={{ width: "10%" }} />
                    <col style={{ width: "12%" }} />
                    <col style={{ width: "14%" }} />
                    <col style={{ width: "13%" }} />
                    <col style={{ width: "19%" }} />
                  </colgroup>

                  <thead>
                    <tr>
                      <th className="is-left">Tryout</th>
                      <th>Soal</th>
                      <th><IconClock size={13} style={{ verticalAlign: "-2px", marginRight: 2 }} />Durasi</th>
                      <th>Keterangan</th>
                      <th>Status</th>
                      <th>Aksi</th>
                    </tr>
                  </thead>

                  <tbody>
                    {paginatedTryouts.map((tryout) => {
                      const normalizedProfileGrade = (profile?.grade || "")
                        .replace(/^kelas\s+/i, "")
                        .trim()
                        .toLowerCase();
                      const normalizedTryoutGrade = (tryout.grade || "")
                        .replace(/^kelas\s+/i, "")
                        .trim()
                        .toLowerCase();
                      const matchesStudentGrade = Boolean(
                        normalizedProfileGrade &&
                          normalizedTryoutGrade &&
                          normalizedProfileGrade === normalizedTryoutGrade
                      );

                      const isResuming = tryout.attempt_status === "IN_PROGRESS";
                      const scheduleStatus = tryout.schedule_status || "OPEN";
                      const isScheduled = scheduleStatus === "SCHEDULED";
                      const isExpired = scheduleStatus === "EXPIRED";
                      const canStart =
                        tryout.is_active && (isResuming || scheduleStatus === "OPEN");

                      const meta = [
                        getSubjectName(tryout.subject_id),
                        tryout.grade ? `Kelas ${tryout.grade}` : null,
                        matchesStudentGrade ? "Sesuai kelasmu" : null,
                        tryout.requires_access_code ? "Perlu PIN" : null,
                        tryout.start_at ? `Buka: ${formatDateTime(tryout.start_at)}` : null,
                        tryout.end_at ? `Tutup: ${formatDateTime(tryout.end_at)}` : null,
                      ]
                        .filter(Boolean)
                        .join(" · ");

                      return (
                        <tr key={tryout.id}>
                          <td>
                            <div
                              className="score-primary is-strong score-ellipsis"
                              title={tryout.title}
                            >
                              {tryout.title}
                            </div>
                            <div
                              className="score-secondary score-ellipsis"
                              title={meta || undefined}
                            >
                              {meta || "-"}
                            </div>
                          </td>

                          <td className="is-center is-nowrap">
                            <span className="score-value">
                              {tryout.total_questions ?? 0}
                            </span>
                          </td>

                          <td className="is-center is-nowrap">
                            {tryout.duration_minutes ?? 0} menit
                          </td>

                          <td className="is-center">
                            <span
                              className={`score-badge is-${(tryout.difficulty || "").toLowerCase()}`}
                            >
                              {getDifficultyLabel(tryout.difficulty)}
                            </span>
                          </td>

                          <td className="is-center">
                            {!tryout.is_active ? (
                              <span className="score-badge is-fail">Tidak tersedia</span>
                            ) : isScheduled ? (
                              <span className="score-badge is-attempt">Terjadwal</span>
                            ) : isExpired ? (
                              <span className="score-badge is-fail">Ditutup</span>
                            ) : (
                              <span className="score-badge is-pass">Tersedia</span>
                            )}
                          </td>

                          <td className="is-center is-nowrap">
                            <button
                              className="primary-button"
                              onClick={() => handleStartTryout(tryout)}
                              disabled={!canStart || startingId === tryout.id}
                              title="Mulai Tryout"
                            >
                              {startingId === tryout.id ? (
                                "Menyiapkan..."
                              ) : (
                                <>
                                  <IconClipboard size={15} />
                                  {isResuming
                                    ? "Lanjutkan"
                                    : isScheduled
                                      ? "Belum Dibuka"
                                      : isExpired
                                        ? "Sudah Ditutup"
                                        : "Mulai"}
                                </>
                              )}
                            </button>

                            <button
                              className="secondary-button"
                              style={{ marginLeft: 8 }}
                              onClick={() => {
                                setLeaderboardTryoutId(tryout.id);
                                setLeaderboardTitle(tryout.title);
                              }}
                              title="Lihat Papan Peringkat"
                            >
                              <IconTrophy size={15} />
                              Peringkat
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            <Pagination
              currentPage={Math.min(currentPage, totalPages)}
              totalPages={totalPages}
              totalItems={filteredTryouts.length}
              pageSize={TRYOUTS_PER_PAGE}
              itemLabel="tryout"
              onPageChange={setCurrentPage}
            />
          </>
        )}

      </div>

      {leaderboardTryoutId && (
        <LeaderboardModal
          tryoutId={leaderboardTryoutId}
          title={leaderboardTitle}
          onClose={() => setLeaderboardTryoutId(null)}
          currentUserId={profile?.id}
          currentUserRole={profile?.role}
        />
      )}

      {pinModalTryout && (
        <div className="modal-overlay">
          <div
            className="modal"
            style={{ maxWidth: 440 }}
            role="dialog"
            aria-modal="true"
            aria-labelledby="pin-modal-title"
          >
            <div className="modal-header">
              <div>
                <h2 id="pin-modal-title">Masukkan PIN / Token Tryout</h2>
                <p>{pinModalTryout.title}</p>
              </div>
              <button
                type="button"
                className="modal-close"
                aria-label="Tutup dialog"
                onClick={() => setPinModalTryout(null)}
                disabled={startingId === pinModalTryout.id}
              >
                ×
              </button>
            </div>
            <form onSubmit={handlePinSubmit}>
              <div className="modal-content">
                {pinError && (
                  <div className="error-message" role="alert">
                    {pinError}
                  </div>
                )}
                <div className="form-group">
                  <label htmlFor="student-tryout-pin">PIN / Token Akses</label>
                  <input
                    id="student-tryout-pin"
                    type="text"
                    value={pinInput}
                    onChange={(e) => setPinInput(e.target.value)}
                    placeholder="Masukkan PIN dari guru/pengawas"
                    maxLength={32}
                    autoFocus
                    disabled={startingId === pinModalTryout.id}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setPinModalTryout(null)}
                  disabled={startingId === pinModalTryout.id}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  className="primary-button"
                  disabled={startingId === pinModalTryout.id}
                >
                  {startingId === pinModalTryout.id ? "Memeriksa..." : "Mulai Tryout"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

export default StudentTryoutList;
