import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { getStudentPractices, startPracticeAttempt } from "../services/api";
import { IconSearch } from "../components/Icons";
import "../components/ScoreTable.css";
import "./StudentPractices.css";

function StudentPractices() {
  const navigate = useNavigate();
  const [practices, setPractices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [startingId, setStartingId] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [kelasFilter, setKelasFilter] = useState("");

  const loadPractices = useCallback(async () => {
    try {
      const result = await getStudentPractices();
      setPractices(result.practices || []);
      setError("");
    } catch (requestError) {
      setError(requestError.message || "Gagal memuat daftar latihan.");
    } finally {
      setLoading(false);
    }
  }, []);

  async function retryLoading() {
    setLoading(true);
    setError("");
    await loadPractices();
  }

  useEffect(() => {
    let active = true;
    getStudentPractices()
      .then((result) => {
        if (!active) return;
        setPractices(result.practices || []);
        setError("");
      })
      .catch((requestError) => {
        if (active) {
          setError(requestError.message || "Gagal memuat daftar latihan.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function openPractice(practice) {
    if (practice.active_attempt_id) {
      navigate(`/student/practice-attempts/${practice.active_attempt_id}`);
      return;
    }
    setStartingId(practice.id);
    try {
      const attempt = await startPracticeAttempt(practice.id);
      navigate(`/student/practice-attempts/${attempt.attempt_id}`);
    } catch (requestError) {
      toast.error(requestError.message || "Tidak dapat memulai latihan.");
    } finally {
      setStartingId(null);
    }
  }

  const availableSubjects = useMemo(
    () =>
      Array.from(new Set(practices.map((p) => p.subject_name).filter(Boolean))).sort(),
    [practices]
  );

  const availableKelas = useMemo(
    () =>
      Array.from(
        new Set(practices.flatMap((p) => p.kelas_list || []).filter(Boolean))
      ).sort(),
    [practices]
  );

  const filteredPractices = useMemo(() => {
    const keyword = search.trim().toLowerCase();
    return practices.filter((practice) => {
      const matchesSearch =
        !keyword ||
        (practice.title || "").toLowerCase().includes(keyword) ||
        (practice.description || "").toLowerCase().includes(keyword) ||
        (practice.subject_name || "").toLowerCase().includes(keyword) ||
        (practice.kelas_list || []).some((k) => k.toLowerCase().includes(keyword)) ||
        (practice.materi_list || []).some((m) => m.toLowerCase().includes(keyword));

      const matchesSubject =
        !subjectFilter || practice.subject_name === subjectFilter;

      const matchesKelas =
        !kelasFilter || (practice.kelas_list || []).includes(kelasFilter);

      return matchesSearch && matchesSubject && matchesKelas;
    });
  }, [practices, search, subjectFilter, kelasFilter]);

  const hasActiveFilter = Boolean(search.trim() || subjectFilter || kelasFilter);

  return (
    <div className="student-practice-page">
      <header className="page-header student-practice-header">
        <div>
          <h1>Latihan</h1>
          <p>Berlatih sebanyak yang diperlukan dan lihat pembahasan setelah menjawab.</p>
        </div>
      </header>

      {loading ? (
        <div className="student-practice-state">Memuat latihan...</div>
      ) : error ? (
        <div className="student-practice-state is-error" role="alert">
          <p>{error}</p>
          <button type="button" className="secondary-button" onClick={retryLoading}>
            Coba lagi
          </button>
        </div>
      ) : practices.length === 0 ? (
        <div className="student-practice-state">
          Belum ada latihan yang diterbitkan. Silakan periksa kembali nanti.
        </div>
      ) : (
        <>
          <div className="score-toolbar" style={{ marginBottom: 16 }}>
            <label className="score-search">
              <IconSearch size={16} />
              <input
                type="text"
                placeholder="Cari latihan, materi, kelas..."
                aria-label="Cari latihan"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>

            <select
              className={`score-select${subjectFilter ? " is-active" : ""}`}
              aria-label="Filter mata pelajaran latihan"
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
            >
              <option value="">Semua Mapel</option>
              {availableSubjects.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>

            {availableKelas.length > 0 && (
              <select
                className={`score-select${kelasFilter ? " is-active" : ""}`}
                aria-label="Filter kelas latihan"
                value={kelasFilter}
                onChange={(e) => setKelasFilter(e.target.value)}
              >
                <option value="">Semua Kelas</option>
                {availableKelas.map((kelas) => (
                  <option key={kelas} value={kelas}>
                    {kelas}
                  </option>
                ))}
              </select>
            )}

            {hasActiveFilter && (
              <button
                type="button"
                className="score-reset"
                onClick={() => {
                  setSearch("");
                  setSubjectFilter("");
                  setKelasFilter("");
                }}
              >
                Reset filter
              </button>
            )}
          </div>

          {filteredPractices.length === 0 ? (
            <div className="student-practice-state">
              Tidak ada latihan yang cocok dengan filter yang dipilih.
            </div>
          ) : (
            <div className="student-practice-grid">
              {filteredPractices.map((practice) => (
            <article className="student-practice-card" key={practice.id}>
              <div className="student-practice-card-heading">
                <span className="student-practice-subject">{practice.subject_name}</span>
                {practice.active_attempt_id && (
                  <span className="student-practice-resume">Sedang dikerjakan</span>
                )}
              </div>
              <h2>{practice.title}</h2>
              {practice.description && <p>{practice.description}</p>}
              {(practice.kelas_list?.length > 0 || practice.materi_list?.length > 0) && (
                <p style={{ fontSize: 13, color: "var(--muted)", marginTop: 4 }}>
                  {[
                    practice.kelas_list?.length > 0 ? practice.kelas_list.join(", ") : null,
                    practice.materi_list?.length > 0 ? practice.materi_list.join(", ") : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              )}
              <dl className="student-practice-stats">
                <div>
                  <dt>Jumlah soal</dt>
                  <dd>{practice.question_count}</dd>
                </div>
                <div>
                  <dt>Sudah selesai</dt>
                  <dd>{practice.completed_attempt_count} kali</dd>
                </div>
              </dl>
              <button
                type="button"
                className="primary-button"
                onClick={() => openPractice(practice)}
                disabled={startingId === practice.id}
              >
                {startingId === practice.id
                  ? "Membuka..."
                  : practice.active_attempt_id
                    ? "Lanjutkan latihan"
                    : practice.completed_attempt_count
                      ? "Ulangi latihan"
                      : "Mulai latihan"}
              </button>
            </article>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default StudentPractices;
