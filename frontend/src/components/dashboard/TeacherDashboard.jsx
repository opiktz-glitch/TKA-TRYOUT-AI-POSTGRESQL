import StatCard from "../StatCard";
import { Link } from "react-router-dom";
import "../ScoreTable.css";
import {
  IconBarChart,
  IconClipboard,
  IconCpu,
  IconGraduationCap,
  IconNotebook,
  IconTarget,
  IconTrendingUp,
} from "../Icons";
import { truncateText } from "../../utils/dashboardUtils";

export default function TeacherDashboard({ data }) {
  const {
    aiCardError,
    aiCardLoading,
    aiCardStatus,
    teacherStats,
    teacherActivity,
    dashFailed,
    dashLoading,
    show,
    navigate,
  } = data;

  const aiBadgeClass = aiCardLoading
    ? "is-none"
    : aiCardError || !aiCardStatus?.online
      ? "is-fail"
      : "is-pass";

  const aiBadgeLabel = aiCardLoading
    ? "Memeriksa AI..."
    : aiCardError || !aiCardStatus?.online
      ? "AI Tidak Terhubung"
      : `AI Siap (${aiCardStatus.active_provider || "Aktif"})`;
  return (
    <>
        <div className="stat-grid dashboard-stat-grid">
          <StatCard
            icon={<IconNotebook />}
            title="Soal Saya"
            value={show(teacherStats.totalSoal)}
            description={
              dashLoading
                ? "Memuat…"
                : dashFailed
                  ? "Gagal dimuat"
                  : teacherStats.soalTanpaPembahasan > 0
                    ? `${teacherStats.soalTanpaPembahasan} tanpa pembahasan`
                    : "Semua soal aktif berpembahasan"
            }
          />

          <StatCard
            icon={<IconClipboard />}
            title="Tryout Saya"
            value={show(teacherStats.totalTryout)}
            description={
              dashLoading
                ? "Memuat…"
                : dashFailed
                  ? "Gagal dimuat"
                  : `${teacherStats.publishedLatihan ?? 0}/${teacherStats.totalLatihan ?? 0} latihan terbit`
            }
          />

          <StatCard
            icon={<IconGraduationCap />}
            title="Peserta"
            value={show(teacherStats.totalPeserta)}
            description="Peserta tryout"
            linkLabel="Lihat semua →"
            onLinkClick={() => navigate("/teacher/scores")}
          />

          <StatCard
            icon={<IconBarChart />}
            title="Hasil"
            value={show(teacherStats.totalHasil)}
            description="Hasil pengerjaan"
            linkLabel="Lihat semua →"
            onLinkClick={() => navigate("/teacher/scores")}
          />
        </div>

        <div className="dashboard-grid">
          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Aktivitas Guru</h3>

                <p>Aktivitas pengelolaan pembelajaran</p>
              </div>
              <span
                className={`score-badge ${aiBadgeClass}`}
                title={aiCardStatus?.reason || aiCardError || "Status layanan generator soal AI"}
                style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
              >
                <IconCpu size={14} />
                {aiBadgeLabel}
              </span>
            </div>

            <div className="activity-list">
              <Link
                to="/questions"
                className="activity-item activity-item-clickable"
              >
                <div className="activity-icon">
                  <IconNotebook size={18} />
                </div>

                <div className="activity-content">
                  <strong>Bank Soal</strong>

                  <span>
                    {dashLoading
                      ? "Memuat aktivitas soal..."
                      : dashFailed
                      ? "Gagal dimuat"
                      : teacherActivity.latestQuestion
                        ? truncateText(
                            teacherActivity.latestQuestion.question_text,
                            60,
                          )
                        : "Belum ada soal yang Anda buat"}
                  </span>
                </div>

                {!dashLoading && !dashFailed && !teacherActivity.latestQuestion && (
                  <span className="activity-cta">
                    + Tambah Soal
                  </span>
                )}
              </Link>

              <Link
                to="/tryouts"
                className="activity-item activity-item-clickable"
              >
                <div className="activity-icon">
                  <IconClipboard size={18} />
                </div>

                <div className="activity-content">
                  <strong>Tryout</strong>

                  <span>
                    {dashLoading
                      ? "Memuat aktivitas tryout..."
                      : dashFailed
                      ? "Gagal dimuat"
                      : teacherActivity.latestTryout
                        ? teacherActivity.latestTryout.title
                        : "Belum ada tryout yang Anda buat"}
                  </span>
                </div>

                {!dashLoading && !dashFailed && !teacherActivity.latestTryout && (
                  <span className="activity-cta">
                    + Buat Tryout
                  </span>
                )}
              </Link>

              <Link
                to="/practices"
                className="activity-item activity-item-clickable"
              >
                <div className="activity-icon">
                  <IconTarget size={18} />
                </div>

                <div className="activity-content">
                  <strong>Latihan Mandiri</strong>

                  <span>
                    {dashLoading
                      ? "Memuat aktivitas latihan..."
                      : dashFailed
                        ? "Gagal dimuat"
                        : teacherActivity.latestPractice
                          ? `${teacherActivity.latestPractice.title} (${teacherStats.publishedLatihan ?? 0} terbit)`
                          : "Belum ada latihan yang Anda buat"}
                  </span>
                </div>

                {!dashLoading && !dashFailed && !teacherActivity.latestPractice && (
                  <span className="activity-cta">
                    + Buat Latihan
                  </span>
                )}
              </Link>
            </div>
          </section>

          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Akses Cepat</h3>

                <p>Menu guru</p>
              </div>
            </div>

            <div className="quick-menu">
              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/questions")}
              >
                <span>
                  <IconNotebook size={20} />
                </span>

                <div>
                  <strong>Bank Soal</strong>

                  <small>Kelola &amp; generate soal</small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/tryouts")}
              >
                <span>
                  <IconClipboard size={20} />
                </span>

                <div>
                  <strong>Paket Tryout</strong>

                  <small>Buat &amp; kelola tryout</small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/practices")}
              >
                <span>
                  <IconTarget size={20} />
                </span>

                <div>
                  <strong>Kelola Latihan</strong>

                  <small>Latihan mandiri siswa</small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/teacher/scores")}
              >
                <span>
                  <IconBarChart size={20} />
                </span>

                <div>
                  <strong>Hasil Peserta</strong>

                  <small>Lihat hasil tryout</small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/teacher/reports")}
              >
                <span>
                  <IconTrendingUp size={20} />
                </span>

                <div>
                  <strong>Laporan &amp; Analisis</strong>

                  <small>Statistik &amp; butir soal</small>
                </div>
              </button>
            </div>
          </section>
        </div>
    </>
  );
}
