import {
  IconClipboard,
  IconTarget,
  IconTrophy,
  IconTrendingUp,
  IconBarChart,
} from "../Icons";
import StatCard from "../StatCard";
import { Link } from "react-router-dom";
import "../ScoreTable.css";
import { shortDate, scoreTier, TREND_WIDTH, TREND_HEIGHT, TREND_PADDING_X, TREND_PADDING_BOTTOM, TREND_GRID_VALUES, trendValueToY, buildTrendPoints } from "../../utils/dashboardUtils";
import { formatDate } from "../../utils/date";

export default function StudentDashboard({ data }) {
  const {
    studentStats,
    sortedStudentPreview,
    dashFailed,
    dashLoading,
    show,
    navigate,
    studentPracticePreview,
    studentPracticeSummary,
    studentScoreTrend,
    studentSubjectBreakdown,
  } = data;
  return (
    <>
        <div className="stat-grid dashboard-stat-grid">
          <StatCard
            icon={<IconClipboard />}
            title="Tryout Tersedia"
            value={show(studentStats.tryoutTersedia)}
            description="Tryout resmi siap dikerjakan"
          />

          <StatCard
            icon={<IconTarget />}
            title="Tryout Diikuti"
            value={show(studentStats.tryoutDiikuti)}
            description="Sudah dikerjakan"
          />

          <StatCard
            icon={<IconTrophy />}
            title="Nilai Terakhir"
            value={show(studentStats.nilaiTerakhir ?? "-")}
            description={
              dashFailed
                ? "Gagal dimuat"
                : studentStats.lastAttemptDate
                  ? formatDate(studentStats.lastAttemptDate)
                  : "Belum ada nilai"
            }
            linkLabel="Lihat semua →"
            onLinkClick={() => navigate("/student/history")}
          />

          <StatCard
            icon={<IconTrendingUp />}
            title="Rata-rata"
            value={show(studentStats.rataRata ?? "-")}
            description={
              dashFailed
                ? "Gagal dimuat"
                : studentStats.tryoutDiikuti > 0
                  ? `Dari ${studentStats.tryoutDiikuti} tryout`
                  : "Belum ada data"
            }
          />
        </div>

        <div className="dashboard-grid">
          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Tryout Terbaru</h3>

                <p>Tryout yang tersedia untuk Anda</p>
              </div>
            </div>

            <div className="activity-list">
              {sortedStudentPreview.length === 0 && (
                <div className="activity-item">
                  <div className="activity-icon">
                    <IconClipboard size={18} />
                  </div>

                  <div className="activity-content">
                    <strong>
                      {dashLoading
                        ? "Memuat tryout..."
                        : dashFailed
                          ? "Gagal memuat tryout"
                          : "Belum ada tryout"}
                    </strong>

                    <span>
                      {dashLoading
                        ? "Mengambil tryout yang tersedia"
                        : dashFailed
                        ? "Gunakan tombol Coba lagi di bagian atas dashboard"
                        : "Tryout yang tersedia akan muncul di sini"}
                    </span>
                  </div>
                </div>
              )}

              {sortedStudentPreview.map((tryout) => {
                const isSubmitted = tryout.attempt_status === "SUBMITTED";
                const isInProgress = tryout.attempt_status === "IN_PROGRESS";

                // Selesai -> lihat hasilnya di Riwayat, belum
                // dikerjakan/sedang dikerjakan -> lanjut/mulai
                // dari Daftar Tryout (mengikuti alur yang sama
                // dengan tombol "Mulai Tryout" di Akses Cepat).
                const targetPath = isSubmitted
                  ? "/student/history"
                  : "/student/tryouts";

                return (
                  <Link
                    to={targetPath}
                    className={`activity-item activity-item-clickable${
                      isInProgress ? " activity-item-urgent" : ""
                    }`}
                    key={tryout.id}
                  >
                    <div className="activity-icon">
                      <IconClipboard size={18} />
                    </div>

                    <div className="activity-content">
                      <strong>{tryout.title}</strong>

                      <span>{tryout.subject_name || "-"}</span>
                    </div>

                    {isSubmitted && (
                      <span className="score-badge is-pass">
                        Selesai ({tryout.score ?? "-"})
                      </span>
                    )}

                    {isInProgress && (
                      <span className="score-badge is-incomplete">
                        Sedang dikerjakan
                      </span>
                    )}

                    {!tryout.attempt_status && (
                      <span className="score-badge is-none">
                        Belum dikerjakan
                      </span>
                    )}

                    {isInProgress && (
                      <span className="activity-cta">
                        Lanjutkan
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </section>

          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Akses Cepat</h3>

                <p>Menu siswa</p>
              </div>
            </div>

            <div className="quick-menu">
              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/student/tryouts")}
              >
                <span>
                  <IconClipboard size={20} />
                </span>

                <div>
                  <strong>Mulai Tryout</strong>

                  <small>Tryout resmi berbatas waktu</small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/student/practices")}
              >
                <span>
                  <IconTarget size={20} />
                </span>

                <div>
                  <strong>Latihan Mandiri</strong>

                  <small>
                    {dashLoading
                      ? "Memuat latihan..."
                      : dashFailed
                        ? "Latihan soal dengan pembahasan"
                        : `${studentPracticeSummary.publishedCount} paket latihan tersedia`}
                  </small>
                </div>
              </button>

              <button
                type="button"
                className="quick-menu-item"
                onClick={() => navigate("/student/history")}
              >
                <span>
                  <IconBarChart size={20} />
                </span>

                <div>
                  <strong>Riwayat & Nilai</strong>

                  <small>Hasil semua tryout</small>
                </div>
              </button>
            </div>
          </section>
        </div>

        <div className="dashboard-card">
          <div className="card-header">
            <div>
              <h3>Tren Nilai</h3>

              <p>Perkembangan dari beberapa tryout terakhir</p>
            </div>
          </div>

          <div className="trend-chart-body">
            {studentScoreTrend.length === 0 && (
              <div className="activity-item">
                <div className="activity-icon">
                  <IconTrendingUp size={18} />
                </div>

                <div className="activity-content">
                  <strong>
                    {dashLoading
                      ? "Memuat tren nilai..."
                      : dashFailed
                        ? "Gagal memuat tren nilai"
                        : "Belum ada tren nilai"}
                  </strong>

                  <span>
                    {dashLoading
                      ? "Mengambil data nilai tryout"
                      : dashFailed
                      ? "Gunakan tombol Coba lagi di bagian atas dashboard"
                      : "Selesaikan beberapa tryout untuk melihat grafiknya di sini"}
                  </span>
                </div>
              </div>
            )}

            {studentScoreTrend.length > 0 &&
              (() => {
                const scores = studentScoreTrend.map((item) => item.score);
                const points = buildTrendPoints(scores);
                const baselineY = TREND_HEIGHT - TREND_PADDING_BOTTOM;

                const linePoints = points.map((p) => `${p.x},${p.y}`).join(" ");

                const areaPoints =
                  points.length > 1
                    ? `${points[0].x},${baselineY} ${linePoints} ${
                        points[points.length - 1].x
                      },${baselineY}`
                    : "";

                const lastScore = scores[scores.length - 1];
                const prevScore =
                  scores.length > 1 ? scores[scores.length - 2] : null;
                const delta = prevScore !== null ? lastScore - prevScore : null;

                return (
                  <>
                    <div className="trend-chart-top">
                      <span className={`score-badge ${scoreTier(lastScore)}`}>
                        Terakhir: {lastScore}
                      </span>

                      {delta !== null && delta !== 0 && (
                        <span
                          className={`trend-delta ${
                            delta > 0 ? "is-up" : "is-down"
                          }`}
                        >
                          {delta > 0
                            ? `▲ Naik ${delta.toFixed(1)} poin`
                            : `▼ Turun ${Math.abs(delta).toFixed(1)} poin`}{" "}
                          dari tryout sebelumnya
                        </span>
                      )}

                      {delta === 0 && (
                        <span className="trend-delta is-flat">
                          → Sama dengan tryout sebelumnya
                        </span>
                      )}
                    </div>

                    <div style={{ position: "relative", width: "100%", height: "110px" }}>
                      <svg
                        className="trend-chart-svg"
                        viewBox={`0 0 ${TREND_WIDTH} ${TREND_HEIGHT}`}
                        preserveAspectRatio="none"
                        style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}
                      >
                        {TREND_GRID_VALUES.map((value) => (
                          <line
                            key={value}
                            x1={TREND_PADDING_X}
                            x2={TREND_WIDTH - TREND_PADDING_X}
                            y1={trendValueToY(value)}
                            y2={trendValueToY(value)}
                            className="trend-chart-grid"
                            vectorEffect="non-scaling-stroke"
                          />
                        ))}

                        {areaPoints && (
                          <polygon
                            points={areaPoints}
                            className="trend-chart-area"
                          />
                        )}

                        {points.length > 1 && (
                          <polyline
                            points={linePoints}
                            className="trend-chart-line"
                            vectorEffect="non-scaling-stroke"
                          />
                        )}
                      </svg>

                      {/* Label Sumbu Y (HTML) */}
                      {TREND_GRID_VALUES.map((value) => (
                        <span
                          key={value}
                          style={{
                            position: "absolute",
                            left: "2px",
                            top: `${(trendValueToY(value) / TREND_HEIGHT) * 100}%`,
                            transform: "translateY(-50%)",
                            fontSize: "10px",
                            color: "#9ca3af",
                            fontWeight: "500",
                          }}
                        >
                          {value}
                        </span>
                      ))}

                      {/* Titik Data & Nilai (HTML) */}
                      {points.map((p, i) => (
                        <div
                          key={studentScoreTrend[i].attempt_id}
                          style={{
                            position: "absolute",
                            left: `${(p.x / TREND_WIDTH) * 100}%`,
                            top: `${(p.y / TREND_HEIGHT) * 100}%`,
                            transform: "translate(-50%, -50%)",
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "center",
                            pointerEvents: "none",
                            zIndex: 10,
                          }}
                        >
                          <span
                            style={{
                              position: "absolute",
                              bottom: "10px",
                              fontSize: "13px",
                              fontWeight: "700",
                              color: "#374151",
                              whiteSpace: "nowrap",
                              textShadow: "0 1px 3px rgba(255,255,255,0.9)"
                            }}
                          >
                            {scores[i]}
                          </span>

                          <div
                            className={`trend-chart-dot-html ${scoreTier(scores[i])}`}
                            style={{ pointerEvents: "auto" }}
                            title={`${studentScoreTrend[i].tryout_title} — ${scores[i]} (${shortDate(studentScoreTrend[i].finished_at)})`}
                          />
                        </div>
                      ))}
                    </div>

                    <div className="trend-chart-axis">
                      {studentScoreTrend.length <= 5 ? (
                        points.map((p, i) => (
                          <span
                            key={studentScoreTrend[i].attempt_id}
                            style={{
                              position: "absolute",
                              left: `${(p.x / TREND_WIDTH) * 100}%`,
                              transform: "translateX(-50%)",
                            }}
                          >
                            {shortDate(studentScoreTrend[i].finished_at)}
                          </span>
                        ))
                      ) : (
                        <>
                          <span>
                            {shortDate(studentScoreTrend[0].finished_at)}
                          </span>

                          <span>
                            {shortDate(
                              studentScoreTrend[studentScoreTrend.length - 1]
                                .finished_at,
                            )}
                          </span>
                        </>
                      )}
                    </div>

                    <div className="trend-chart-legend">
                      <span className="trend-chart-legend-item">
                        <span className="trend-chart-legend-dot is-pass" />
                        Baik (≥75)
                      </span>

                      <span className="trend-chart-legend-item">
                        <span className="trend-chart-legend-dot is-medium" />
                        Cukup (60–74)
                      </span>

                      <span className="trend-chart-legend-item">
                        <span className="trend-chart-legend-dot is-fail" />
                        Perlu ditingkatkan (&lt;60)
                      </span>
                    </div>

                    {studentScoreTrend.length === 1 && (
                      <p className="trend-chart-hint">
                        Kerjakan tryout lain untuk mulai melihat tren
                        naik/turun.
                      </p>
                    )}
                  </>
                );
              })()}
          </div>
        </div>

        <div className="dashboard-grid">
          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Latihan Mandiri</h3>

                <p>
                  {studentPracticeSummary.inProgressCount > 0
                    ? `${studentPracticeSummary.inProgressCount} latihan sedang berlangsung · pembahasan langsung`
                    : "Latihan soal bebas waktu dengan pembahasan langsung"}
                </p>
              </div>
              <Link to="/student/practices" className="link-button">
                Lihat semua →
              </Link>
            </div>

            <div className="activity-list">
              {studentPracticePreview.length === 0 && (
                <div className="activity-item">
                  <div className="activity-icon">
                    <IconTarget size={18} />
                  </div>

                  <div className="activity-content">
                    <strong>
                      {dashLoading
                        ? "Memuat latihan..."
                        : dashFailed
                          ? "Gagal memuat latihan"
                          : "Belum ada paket latihan"}
                    </strong>

                    <span>
                      {dashLoading
                        ? "Mengambil paket latihan yang diterbitkan"
                        : dashFailed
                          ? "Gunakan tombol Coba lagi di bagian atas dashboard"
                          : "Paket latihan yang diterbitkan guru akan muncul di sini"}
                    </span>
                  </div>
                </div>
              )}

              {studentPracticePreview.map((practice) => {
                const isInProgress = practice.attempt_status === "IN_PROGRESS";
                const isCompleted = practice.attempt_status === "COMPLETED";

                return (
                  <Link
                    to="/student/practices"
                    className={`activity-item activity-item-clickable${
                      isInProgress ? " activity-item-urgent" : ""
                    }`}
                    key={practice.id}
                  >
                    <div className="activity-icon">
                      <IconTarget size={18} />
                    </div>

                    <div className="activity-content">
                      <strong>{practice.title}</strong>

                      <span>
                        {practice.subject_name || "-"} · {practice.question_count} soal
                      </span>
                    </div>

                    {isCompleted && (
                      <span className="score-badge is-pass">
                        Selesai ({practice.correct_count ?? 0} benar)
                      </span>
                    )}

                    {isInProgress && (
                      <span className="score-badge is-incomplete">
                        Sedang dikerjakan
                      </span>
                    )}

                    {!practice.attempt_status && (
                      <span className="score-badge is-none">
                        Belum dikerjakan
                      </span>
                    )}

                    {isInProgress && (
                      <span className="activity-cta">
                        Lanjutkan
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </section>

          <section className="dashboard-card">
            <div className="card-header">
              <div>
                <h3>Nilai per Mata Pelajaran</h3>

                <p>
                  Rata-rata tryout resmi, diurutkan dari yang paling lemah
                </p>
              </div>
            </div>

            <div className="activity-list">
              {studentSubjectBreakdown.length === 0 && (
                <div className="activity-item">
                  <div className="activity-icon">
                    <IconBarChart size={18} />
                  </div>

                  <div className="activity-content">
                    <strong>
                      {dashLoading
                        ? "Memuat nilai..."
                        : dashFailed
                          ? "Gagal memuat nilai"
                          : "Belum ada nilai"}
                    </strong>

                    <span>
                      {dashLoading
                        ? "Mengambil nilai per mata pelajaran"
                        : dashFailed
                        ? "Gunakan tombol Coba lagi di bagian atas dashboard"
                        : "Kerjakan tryout untuk melihat breakdown nilai per mata pelajaran"}
                    </span>
                  </div>
                </div>
              )}

              {studentSubjectBreakdown.map((subject, index) => {
                const badgeClass = scoreTier(subject.avg_score);

                return (
                  <div className="subject-breakdown-row" key={subject.subject_id}>
                    <div className="subject-breakdown-head">
                      <span className="subject-breakdown-name">
                        {subject.subject_name}
                        {index === 0 && studentSubjectBreakdown.length > 1 && (
                          <span className="subject-breakdown-flag">
                            Paling lemah
                          </span>
                        )}
                      </span>

                      <span className={`score-badge ${badgeClass}`}>
                        {subject.avg_score}
                      </span>
                    </div>

                    <div className="subject-breakdown-track">
                      <div
                        className={`subject-breakdown-fill ${badgeClass}`}
                        style={{
                          width: `${Math.max(0, Math.min(100, subject.avg_score))}%`,
                        }}
                      />
                    </div>

                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 8,
                        flexWrap: "wrap",
                      }}
                    >
                      <span className="subject-breakdown-meta">
                        Dari {subject.attempt_count} tryout
                      </span>
                      {index === 0 && (
                        <button
                          type="button"
                          className="link-button"
                          onClick={() => navigate("/student/practices")}
                        >
                          Latih mapel ini →
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        </div>
    </>
  );
}
