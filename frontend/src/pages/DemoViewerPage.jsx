import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  getAdminDashboardSummary,
  getAdminLiveSummary,
  getAdminReportOverview,
  getAdminScores,
  getPracticeReview,
  getPractices,
  getQuestion,
  getQuestions,
  getStudentProfiles,
  getTeacherProfiles,
  getTryoutReview,
  getTryouts,
} from "../services/api";
import { ROLES } from "../constants/roles";
import { useAuth } from "../auth/AuthContext";
import "./DemoViewerPage.css";

const MODULES = {
  dashboard: { title: "Dashboard", load: loadDashboard },
  questions: { title: "Bank Soal", load: () => getQuestions({ page: 1, limit: 30 }) },
  tryouts: { title: "Paket Tryout", load: getTryouts },
  students: { title: "Data Siswa", load: getStudentProfiles },
  teachers: { title: "Data Guru", load: getTeacherProfiles },
  scores: { title: "Nilai", load: () => getAdminScores() },
  reports: { title: "Laporan", load: getAdminReportOverview },
  practices: { title: "Latihan Siswa", load: getPractices },
};

const MODULE_LINKS = Object.entries(MODULES).map(([id, module]) => ({
  id,
  title: module.title,
}));

async function loadDashboard() {
  const [summary, live] = await Promise.all([
    getAdminDashboardSummary(),
    getAdminLiveSummary(),
  ]);
  return { ...summary, live };
}

function listForModule(moduleId, data) {
  if (moduleId === "questions") return data?.data ?? [];
  if (moduleId === "practices") return data?.practices ?? [];
  if (moduleId === "dashboard") return [];
  if (moduleId === "reports") return [];
  return Array.isArray(data) ? data : [];
}

function recordTitle(moduleId, item, index) {
  if (moduleId === "questions") return item.question_text || `Soal ${index + 1}`;
  if (moduleId === "tryouts" || moduleId === "practices") return item.title || `Data ${index + 1}`;
  if (moduleId === "students") return item.full_name || `Siswa ${index + 1}`;
  if (moduleId === "teachers") return item.full_name || `Guru ${index + 1}`;
  if (moduleId === "scores") return `${item.student_name || "Siswa Demo"} — ${item.tryout_title || "Tryout"}`;
  return item.title || item.name || `Data ${index + 1}`;
}

function recordDetails(moduleId, item) {
  if (moduleId === "questions") {
    return [
      ["Tingkat kesulitan", item.difficulty],
      ["Jenis soal", item.question_type],
      ["Pilihan jawaban", item.options?.map((option) => option.option_text).filter(Boolean).join(" | ")],
    ];
  }
  if (moduleId === "tryouts" || moduleId === "practices") {
    return [
      ["Mata pelajaran", item.subject_name],
      ["Tingkat", item.grade],
      ["Jumlah soal", item.total_questions ?? item.total_questions_count],
      ["Durasi", item.duration_minutes ? `${item.duration_minutes} menit` : null],
      ["Status", item.is_active === undefined ? item.status : item.is_active ? "Aktif" : "Nonaktif"],
    ];
  }
  if (moduleId === "students") {
    return [
      ["Kode siswa", item.student_code],
      ["Sekolah", item.school_name],
      ["Kelas", item.class_name || item.grade],
    ];
  }
  if (moduleId === "teachers") {
    return [
      ["Kode guru", item.teacher_code],
      ["Sekolah", item.school_name],
    ];
  }
  if (moduleId === "scores") {
    return [
      ["Mata pelajaran", item.subject_name],
      ["Nilai", item.score],
      ["Persentase", item.percentage == null ? null : `${item.percentage}%`],
      ["Tryout", item.tryout_title],
      ["Guru", item.teacher_name],
    ];
  }
  return Object.entries(item)
    .filter(([, value]) => value === null || ["string", "number", "boolean"].includes(typeof value))
    .slice(0, 8);
}

function DashboardOverview({ data }) {
  const stats = data?.stats ?? {};
  const live = data?.live ?? {};
  const cards = [
    ["Siswa terdaftar", stats.total_students],
    ["Paket tryout", stats.total_tryouts],
    ["Tryout aktif", stats.active_tryouts],
    ["Selesai hari ini", live.finished_today],
  ];

  return (
    <div className="demo-viewer-stats">
      {cards.map(([label, value]) => (
        <article className="demo-viewer-stat" key={label}>
          <span>{label}</span>
          <strong>{value ?? "—"}</strong>
        </article>
      ))}
    </div>
  );
}

export default function DemoViewerPage() {
  const { module: moduleId = "dashboard" } = useParams();
  return <DemoViewerContent key={moduleId} moduleId={moduleId} />;
}

function DemoViewerContent({ moduleId }) {
  const { user } = useAuth();
  const module = MODULES[moduleId];
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedId, setExpandedId] = useState(null);
  const [expandedModule, setExpandedModule] = useState(null);
  const [expandedDetail, setExpandedDetail] = useState(null);

  const loadData = useCallback(
    () => (module ? module.load() : Promise.resolve(null)),
    [module],
  );

  useEffect(() => {
    let active = true;
    loadData()
      .then((result) => {
        if (!active) return;
        setData(result);
        setError("");
        setLoading(false);
      })
      .catch((loadError) => {
        if (!active) return;
        setError(loadError.message || "Data tidak dapat dimuat.");
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadData]);

  function reloadData() {
    setLoading(true);
    setError("");
    loadData()
      .then((result) => {
        setData(result);
        setError("");
      })
      .catch((loadError) => {
        setError(loadError.message || "Data tidak dapat dimuat.");
      })
      .finally(() => setLoading(false));
  }

  async function toggleDetails(item) {
    const itemId = item.id;
    if (expandedModule === moduleId && expandedId === itemId) {
      setExpandedId(null);
      setExpandedModule(null);
      setExpandedDetail(null);
      return;
    }

    setExpandedId(itemId);
    setExpandedModule(moduleId);
    setExpandedDetail(null);
    try {
      if (moduleId === "questions") {
        setExpandedDetail(await getQuestion(itemId));
      } else if (moduleId === "tryouts") {
        setExpandedDetail(await getTryoutReview(itemId));
      } else if (moduleId === "practices") {
        setExpandedDetail(await getPracticeReview(itemId));
      }
    } catch (detailError) {
      setExpandedDetail({ error: detailError.message || "Detail tidak dapat dimuat." });
    }
  }

  if (user?.role !== ROLES.DEMO_VIEWER) {
    return <div className="demo-viewer-card">Halaman ini hanya tersedia untuk akun demo.</div>;
  }

  if (!module) {
    return <div className="demo-viewer-card">Modul demo tidak ditemukan.</div>;
  }

  const records = listForModule(moduleId, data);
  const supportsDetails = ["questions", "tryouts", "practices"].includes(moduleId);

  return (
    <section className="demo-viewer-page">
      <div className="demo-viewer-notice" role="status">
        <strong>Mode demo — hanya melihat</strong>
        <span>Data identitas disamarkan. Kunci jawaban dan pembahasan tidak ditampilkan.</span>
      </div>

      <header className="demo-viewer-header">
        <div>
          <h1>{module.title}</h1>
          <p>Jelajahi data aplikasi tanpa mengubah data produksi.</p>
        </div>
        <button type="button" className="secondary-button" onClick={reloadData} disabled={loading}>
          {loading ? "Memuat..." : "Muat ulang"}
        </button>
      </header>

      <nav className="demo-viewer-nav" aria-label="Modul demo">
        {MODULE_LINKS.map((link) => (
          <Link
            key={link.id}
            className={link.id === moduleId ? "demo-viewer-nav-link is-active" : "demo-viewer-nav-link"}
            to={`/demo/${link.id}`}
            aria-current={link.id === moduleId ? "page" : undefined}
          >
            {link.title}
          </Link>
        ))}
      </nav>

      {loading && <div className="demo-viewer-card" role="status">Memuat data...</div>}
      {!loading && error && (
        <div className="demo-viewer-error" role="alert">
          <p>{error}</p>
          <button type="button" className="secondary-button" onClick={reloadData}>Coba lagi</button>
        </div>
      )}
      {!loading && !error && moduleId === "dashboard" && <DashboardOverview data={data} />}
      {!loading && !error && moduleId === "reports" && (
        <div className="demo-viewer-card">
          <h2>Ringkasan laporan</h2>
          <dl className="demo-viewer-report">
            {Object.entries(data ?? {}).map(([key, value]) => (
              <div key={key}>
                <dt>{key.replaceAll("_", " ")}</dt>
                <dd>{typeof value === "object" ? JSON.stringify(value) : String(value ?? "—")}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {!loading && !error && moduleId !== "dashboard" && moduleId !== "reports" && (
        records.length === 0 ? (
          <div className="demo-viewer-card">Belum ada data untuk ditampilkan.</div>
        ) : (
          <div className="demo-viewer-records">
            {records.map((item, index) => {
              const details = recordDetails(moduleId, item).filter(([, value]) => value !== undefined && value !== null && value !== "");
              const isExpanded = expandedModule === moduleId && expandedId === item.id;
              return (
                <article className="demo-viewer-card" key={item.id ?? index}>
                  <div className="demo-viewer-record-header">
                    <h2>{recordTitle(moduleId, item, index)}</h2>
                    {supportsDetails && (
                      <button type="button" className="secondary-button" onClick={() => toggleDetails(item)}>
                        {isExpanded ? "Tutup detail" : "Lihat detail"}
                      </button>
                    )}
                  </div>
                  {details.length > 0 && (
                    <dl className="demo-viewer-details">
                      {details.map(([label, value]) => (
                        <div key={label}>
                          <dt>{label}</dt>
                          <dd>{String(value)}</dd>
                        </div>
                      ))}
                    </dl>
                  )}
                  {isExpanded && (
                    <div className="demo-viewer-expanded">
                      {!expandedDetail && <span>Memuat detail...</span>}
                      {expandedDetail?.error && <span role="alert">{expandedDetail.error}</span>}
                      {expandedDetail?.questions?.map((question) => (
                        <div key={question.question_number} className="demo-viewer-question">
                          <strong>Soal {question.question_number}</strong>
                          <p>{question.question_text}</p>
                          <ul>
                            {question.options?.map((option) => (
                              <li key={option.option_code}>{option.option_code}. {option.option_text}</li>
                            ))}
                          </ul>
                        </div>
                      ))}
                      {expandedDetail && !expandedDetail.error && !expandedDetail.questions && (
                        <p>{expandedDetail.question_text}</p>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )
      )}
      {!loading && !error && moduleId === "questions" && data?.total > records.length && (
        <p className="demo-viewer-caption">Menampilkan {records.length} dari {data.total} soal pertama.</p>
      )}
    </section>
  );
}
