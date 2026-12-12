import { useState } from "react";
import { Link } from "react-router-dom";

import StatCard from "../components/StatCard";
import HardestQuestionList from "../components/HardestQuestionList";
import ItemAnalysisModal from "../components/ItemAnalysisModal";
import {
  IconBarChart,
  IconUsers,
  IconTarget,
  IconCheck,
  IconTrophy,
  IconTrendingUp,
} from "../components/Icons";

import "../components/ScoreTable.css";
import "./Report.css";
import {
  PASS_THRESHOLD_PERCENT,
  bucketPassState,
} from "../utils/report";
import { useTeacherReport } from "../hooks/useTeacherReport";
function TeacherReport() {
  const [showItemAnalysis, setShowItemAnalysis] = useState(false);

  const {
    tryoutOptions,
    selectedTryoutId,
    setSelectedTryoutId,
    report,
    loadingOptions,
    loadingReport,
    error,
    maxBucketCount,
    bucketTotal,
    scoreScale,
    insights,
    selectedTryout,
    reportIsForSelected,
    showFailedLink,
    tryoutInfo,
    averagePercent,
    exportCsv,
    printReport,
  } = useTeacherReport();

  return (
    <>
      {/* HEADER */}

      <div className="page-header report-page-header">
        <div>
          <h1>Laporan</h1>
          <p>Analitik hasil tryout: rata-rata skor, distribusi nilai, materi, dan soal tersulit</p>
        </div>

        <div className="report-header-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={printReport}
            disabled={loadingReport || !report}
          >
            Cetak / Simpan PDF
          </button>
          <button
            type="button"
            className="primary-button"
            onClick={exportCsv}
            disabled={loadingReport || !report}
          >
            Ekspor CSV
          </button>
        </div>
      </div>

      {/* PEMILIH TRYOUT */}

      <div className="dashboard-card report-select-card">

        <div className="report-select-row">

          <label className="report-select-label" htmlFor="teacher-report-tryout">
            Pilih Tryout
          </label>

          <select
            id="teacher-report-tryout"
            className="report-select"
            value={selectedTryoutId}
            onChange={(e) => setSelectedTryoutId(e.target.value)}
            disabled={loadingOptions || tryoutOptions.length === 0}
          >
            {tryoutOptions.length === 0 && (
              <option value="">Belum ada tryout</option>
            )}

            {tryoutOptions.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>

        </div>

        {selectedTryout && (
          <div className="report-tryout-info">
            {tryoutInfo.join(" · ")}

            {selectedTryout.is_active === false && (
              <span className="report-tryout-flag">Nonaktif</span>
            )}
          </div>
        )}

        {selectedTryout && (
          <div className="report-tryout-links">
            <Link to={`/teacher/scores?tryout=${selectedTryout.id}`}>
              Lihat daftar nilai
            </Link>

            {showFailedLink && (
              <Link to={`/teacher/scores?tryout=${selectedTryout.id}&status=FAILED`}>
                Lihat siswa yang belum lulus
              </Link>
            )}

            <button
              type="button"
              className="secondary-button"
              onClick={() => setShowItemAnalysis(true)}
            >
              <IconBarChart size={15} /> Analisis Butir Soal
            </button>
          </div>
        )}

      </div>

      {loadingOptions && (
        <div className="loading-message">Memuat daftar tryout...</div>
      )}

      {error && <div className="error-message">{error}</div>}

      {!loadingOptions && tryoutOptions.length === 0 && !error && (
        <div className="empty-message">
          Kamu belum membuat tryout. Buat tryout terlebih dahulu untuk melihat laporan analitiknya.
        </div>
      )}

      {loadingReport && (
        <div className="loading-message">Memuat laporan...</div>
      )}

      {!loadingReport && report && (
        <>

          {/* RINGKASAN */}

          <div className="stat-grid">
            <StatCard
              icon={<IconUsers />}
              title="Total Peserta"
              value={report.total_attempts}
              description="Sudah menyelesaikan tryout"
            />

            <StatCard
              icon={<IconTarget />}
              title="Rata-rata Skor"
              value={report.average_score ?? "-"}
              description={
                scoreScale
                  ? `Dari skor maksimal ${scoreScale}${averagePercent !== null ? ` (${averagePercent}%)` : ""}`
                  : "Dari semua peserta"
              }
            />

            <StatCard
              icon={<IconTrophy />}
              title="Skor Tertinggi"
              value={report.highest_score ?? "-"}
              description={
                report.lowest_score !== null && report.lowest_score !== undefined
                  ? `Terendah: ${report.lowest_score}`
                  : "Belum ada peserta"
              }
            />

            <StatCard
              icon={<IconCheck />}
              title="Tingkat Lulus"
              value={report.pass_rate !== null ? `${report.pass_rate}%` : "-"}
              description="Dari peserta yang selesai"
            />
          </div>

          {/* INSIGHT */}

          {insights.length > 0 && (
            <div className="report-insight">
              {insights.map((text) => (
                <div key={text}>{text}</div>
              ))}
            </div>
          )}

          {/* DISTRIBUSI NILAI */}

          <div className="dashboard-card report-card report-card-spaced">

            <div className="card-header">
              <div>
                <h3>Distribusi Nilai</h3>
                <p>Sebaran perolehan skor peserta (persentase dari skor maksimal)</p>
              </div>
            </div>

            <div className="report-card-body">

              {report.total_attempts === 0 && (
                <div className="empty-message">
                  Belum ada peserta yang menyelesaikan tryout ini.
                </div>
              )}

              {report.total_attempts > 0 && report.score_distribution.map((bucket) => (
                <div className="dist-bar-row" key={bucket.range}>

                  <div className="dist-bar-label">{bucket.range}%</div>

                  <div className="dist-bar-track">
                    <div
                      className={`dist-bar-fill is-${bucketPassState(bucket.range)}`}
                      style={{
                        width: `${(bucket.count / maxBucketCount) * 100}%`,
                      }}
                    />
                  </div>

                  <div className="dist-bar-count is-wide">
                    {bucket.count}
                    <span className="dist-bar-percent">
                      {bucketTotal > 0
                        ? `${Math.round((bucket.count / bucketTotal) * 100)}%`
                        : "0%"}
                    </span>
                  </div>

                </div>
              ))}

              {report.total_attempts > 0 && (
                <div className="dist-legend">
                  <span>
                    <i className="dist-swatch is-below" />
                    Di bawah batas lulus
                  </span>
                  <span>
                    <i className="dist-swatch is-pass" />
                    Lulus
                  </span>
                  <span>
                    <i className="dist-swatch is-mixed" />
                    Batas lulus ({PASS_THRESHOLD_PERCENT}%) ada di rentang ini
                  </span>
                </div>
              )}

            </div>

          </div>

          {/* AKURASI PER MATERI & SUB MATERI */}

          <div className="dashboard-card report-card report-card-spaced">
            <div className="card-header">
              <div>
                <h3>Akurasi per Materi & Sub Materi</h3>
                <p>Pemetaan penguasaan topik peserta pada tryout ini</p>
              </div>
            </div>

            {(!report.topic_breakdown || report.topic_breakdown.length === 0) ? (
              <div className="empty-message">
                Belum ada data jawaban per materi untuk tryout ini.
              </div>
            ) : (
              <div className="table-container">
                <table className="score-table is-compact">
                  <thead>
                    <tr>
                      <th className="is-left">Materi</th>
                      <th className="is-left">Sub Materi</th>
                      <th className="is-center">Jumlah Soal</th>
                      <th className="is-center">Akurasi Peserta</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.topic_breakdown.map((topic, idx) => (
                      <tr key={`${topic.materi}-${topic.sub_materi}-${idx}`}>
                        <td>
                          <span className="score-primary is-strong">{topic.materi}</span>
                        </td>
                        <td>{topic.sub_materi}</td>
                        <td className="is-center">{topic.question_count}</td>
                        <td className="is-center report-metric is-accent">
                          {topic.accuracy_percentage}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* SOAL PALING SERING SALAH */}

          <div className="dashboard-card">

            <div className="card-header">
              <div>
                <h3>Soal Paling Sering Salah</h3>
                <p>10 soal dengan persentase jawaban salah tertinggi</p>
              </div>

              <span className="menu-icon report-accent-icon">
                <IconTrendingUp size={20} />
              </span>
            </div>

            <HardestQuestionList
              questions={report.hardest_questions}
              getSubjectName={() => report.subject_name || "-"}
              getMeta={(q) =>
                [
                  `No. ${q.question_number}`,
                  q.kelas ? `Kelas ${q.kelas}` : null,
                  q.sub_materi || q.materi || null,
                  `${q.correct_count} dari ${report.total_attempts} peserta menjawab benar`,
                ]
                  .filter(Boolean)
                  .join(" · ")
              }
              emptyMessage="Belum ada data jawaban untuk tryout ini."
            />

          </div>

        </>
      )}
      {showItemAnalysis && selectedTryout && (
        <ItemAnalysisModal
          tryoutId={selectedTryout.id}
          title={selectedTryout.title}
          onClose={() => setShowItemAnalysis(false)}
        />
      )}
    </>
  );
}

export default TeacherReport;
