import { useState } from "react";

import StatCard from "../components/StatCard";
import HardestQuestionList from "../components/HardestQuestionList";
import ItemAnalysisModal from "../components/ItemAnalysisModal";
import TrendChart from "../components/TrendChart";
import {
  IconBarChart,
  IconGraduationCap,
  IconUser,
  IconClipboard,
  IconTarget,
  IconTrendingUp,
} from "../components/Icons";

import "../components/ScoreTable.css";
import "./Report.css";
import { useAdminReport } from "../hooks/useAdminReport";
function AdminReport() {
  const [analysisTryout, setAnalysisTryout] = useState(null);

  const {
    report,
    loading,
    filtering,
    filters,
    hasActiveFilters,
    updateFilter,
    resetFilters,
    exportCsv,
    printReport,
    overallPercentage,
    subjectPercentage,
    scoreBarWidth,
    maxTrendCount,
    trendDays,
    trendTotal,
    busiestDay,
  } = useAdminReport();


  return (
    <>
      {/* HEADER */}

      <div className="page-header report-page-header">
        <div>
          <h1>Laporan</h1>
          <p>Ringkasan analitik seluruh sistem: mata pelajaran, materi, dan soal tersulit</p>
        </div>

        <div className="report-header-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={printReport}
            disabled={loading || !report}
          >
            Cetak / Simpan PDF
          </button>
          <button
            type="button"
            className="primary-button"
            onClick={exportCsv}
            disabled={loading || !report}
          >
            Ekspor CSV
          </button>
        </div>
      </div>

      {/* FILTER PERIODE, MAPEL, & KELAS */}

      <div className="dashboard-card report-filter-card">
        <div className="report-filter-grid">
          <div className="report-filter-field">
            <label htmlFor="admin-report-start-date">Dari Tanggal</label>
            <input
              id="admin-report-start-date"
              type="date"
              className="report-filter-input"
              value={filters.startDate}
              onChange={(e) => updateFilter("startDate", e.target.value)}
            />
          </div>

          <div className="report-filter-field">
            <label htmlFor="admin-report-end-date">Sampai Tanggal</label>
            <input
              id="admin-report-end-date"
              type="date"
              className="report-filter-input"
              value={filters.endDate}
              onChange={(e) => updateFilter("endDate", e.target.value)}
            />
          </div>

          <div className="report-filter-field">
            <label htmlFor="admin-report-subject">Mata Pelajaran</label>
            <select
              id="admin-report-subject"
              className="report-filter-input"
              value={filters.subjectId}
              onChange={(e) => updateFilter("subjectId", e.target.value)}
            >
              <option value="">Semua Mata Pelajaran</option>
              {(report?.available_subjects || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div className="report-filter-field">
            <label htmlFor="admin-report-kelas">Kelas</label>
            <select
              id="admin-report-kelas"
              className="report-filter-input"
              value={filters.kelas}
              onChange={(e) => updateFilter("kelas", e.target.value)}
            >
              <option value="">Semua Kelas</option>
              {(report?.available_kelas || []).map((k) => (
                <option key={k} value={k}>
                  Kelas {k}
                </option>
              ))}
            </select>
          </div>

          <div className="report-filter-actions">
            {hasActiveFilters && (
              <button
                type="button"
                className="secondary-button"
                onClick={resetFilters}
                disabled={filtering}
              >
                Reset
              </button>
            )}
          </div>
        </div>
        {filtering && (
          <div className="report-subtext" style={{ marginTop: 8 }}>
            Memperbarui ringkasan laporan...
          </div>
        )}
      </div>

      {loading && (
        <div className="loading-message">Memuat laporan...</div>
      )}


      {!loading && report && (
        <>

          {/* RINGKASAN */}

          <div className="stat-grid">
            <StatCard
              icon={<IconGraduationCap />}
              title="Total Siswa"
              value={report.total_students}
              description="Terdaftar di sistem"
            />

            <StatCard
              icon={<IconUser />}
              title="Total Guru"
              value={report.total_teachers}
              description="Terdaftar di sistem"
            />

            <StatCard
              icon={<IconClipboard />}
              title="Total Tryout"
              value={report.total_tryouts}
              description={`${report.total_attempts} attempt selesai`}
            />

            <StatCard
              icon={<IconTarget />}
              title="Rata-rata Skor Sistem"
              value={overallPercentage !== null ? `${overallPercentage}%` : "-"}
              description="Persen dari skor maksimal, semua tryout"
            />
          </div>

          <div className="report-2-col">
          {/* RATA-RATA SKOR PER MAPEL */}

          <div className="dashboard-card report-card">

            <div className="card-header">
              <div>
                <h3>Rata-rata Skor per Mata Pelajaran</h3>
                <p>Persen dari skor maksimal tiap tryout, dihitung dari seluruh tryout yang sudah diselesaikan siswa</p>
              </div>
            </div>

            <div className="report-card-body">

              {report.average_score_per_subject.length === 0 && (
                <div className="empty-message">
                  Belum ada attempt yang selesai.
                </div>
              )}

              {report.average_score_per_subject.map((subject) => (
                <div className="dist-bar-row" key={subject.subject_id}>

                  <div className="subject-bar-label">{subject.subject_name}</div>

                  <div className="dist-bar-track">
                    <div
                      className="dist-bar-fill"
                      style={{
                        width: `${scoreBarWidth(subjectPercentage(subject))}%`,
                      }}
                    />
                  </div>

                  <div className="dist-bar-count is-wide">
                    {subjectPercentage(subject)}%
                  </div>

                </div>
              ))}

            </div>

          </div>


          {/* GURU PALING AKTIF */}

          <div className="dashboard-card report-card">

            <div className="card-header">
              <div>
                <h3>Mata Pelajaran Tersulit</h3>
                <p>5 mata pelajaran dengan rata-rata nilai terendah dari seluruh siswa</p>
              </div>
            </div>

            {report.average_score_per_subject.length === 0 ? (
              <div className="empty-message">
                Belum ada data nilai mata pelajaran.
              </div>
            ) : (
              <>
                <div className="table-container">
                  <table className="score-table is-compact">
                    <thead>
                      <tr>
                        <th className="is-left">Mata Pelajaran</th>
                        <th title="Rata-rata persentase skor">Rata-rata Skor (%)</th>
                        <th title="Jumlah percobaan siswa pada mata pelajaran ini">Jumlah Percobaan</th>
                      </tr>
                    </thead>

                    <tbody>
                      {[...report.average_score_per_subject]
                        .sort((a, b) => a.average_percentage - b.average_percentage)
                        .slice(0, 5)
                        .map((s, index) => (
                        <tr key={s.subject_id}>
                          <td>
                            <span className="teacher-rank-badge">{index + 1}</span>
                            <span className="score-primary is-strong">{s.subject_name}</span>
                          </td>
                          <td className="is-center report-metric is-danger">{s.average_percentage}%</td>
                          <td className="is-center">{s.total_attempts}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}

          </div>


          </div>

          <div className="report-2-col">

          {/* TREN JUMLAH ATTEMPT */}

          <div className="dashboard-card report-card">

            <div className="card-header">
              <div>
                <h3>Tren Jumlah Attempt</h3>
                <p>Jumlah tryout yang diselesaikan siswa, 14 hari terakhir</p>
              </div>
            </div>

            <TrendChart 
              attemptsTrend={report.attempts_trend} 
              maxTrendCount={maxTrendCount} 
              trendTotal={trendTotal} 
              trendDays={trendDays} 
              busiestDay={busiestDay} 
            />

          </div>


          {/* SOAL PALING SERING SALAH (GLOBAL) */}

          <div className="dashboard-card report-card">

            <div className="card-header">
              <div>
                <h3>Soal Paling Sering Salah</h3>
                <p>10 soal dengan persentase jawaban salah tertinggi di seluruh sistem</p>
              </div>

              <span className="menu-icon report-accent-icon">
                <IconTrendingUp size={20} />
              </span>
            </div>

            <HardestQuestionList
              questions={report.hardest_questions}
              getSubjectName={(q) => q.subject_name || "-"}
              getMeta={(q) =>
                [
                  q.subject_name,
                  q.kelas ? `Kelas ${q.kelas}` : null,
                  q.sub_materi || q.materi || null,
                  `dijawab ${q.total_answered} kali`,
                ]
                  .filter(Boolean)
                  .join(" · ")
              }
              emptyMessage="Belum cukup data jawaban untuk ditampilkan."
            />

          </div>

          </div>

          <div className="report-2-col">

          {/* TOP SISWA */}
          <div className="dashboard-card report-card">
            <div className="card-header">
              <div>
                <h3>Top 5 Siswa Berprestasi</h3>
                <p>Berdasarkan rata-rata nilai dari seluruh tryout yang dikerjakan</p>
              </div>
            </div>
            {(!report.top_students || report.top_students.length === 0) ? (
              <div className="empty-message">Belum ada data siswa.</div>
            ) : (
              <div className="table-container">
                <table className="score-table is-compact">
                  <thead>
                    <tr>
                      <th className="is-left">Nama Siswa</th>
                      <th className="is-center" title="Jumlah paket tryout yang diselesaikan">Tryout Selesai</th>
                      <th className="is-center">Rata-rata Skor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.top_students.map((student, index) => (
                      <tr key={student.student_id}>
                        <td>
                          <span className="teacher-rank-badge">{index + 1}</span>
                          <span className="score-primary">{student.student_name}</span>
                        </td>
                        <td className="is-center">{student.tryouts_taken}</td>
                        <td className="is-center report-metric is-accent">{student.average_percentage}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* POPULAR TRYOUTS */}
          <div className="dashboard-card report-card">
            <div className="card-header">
              <div>
                <h3>Paket Tryout Paling Populer</h3>
                <p>Berdasarkan total attempt yang diselesaikan siswa</p>
              </div>
            </div>
            {(!report.popular_tryouts || report.popular_tryouts.length === 0) ? (
              <div className="empty-message">Belum ada tryout yang dikerjakan.</div>
            ) : (
              <div className="table-container">
                <table className="score-table is-compact">
                  <thead>
                    <tr>
                      <th className="is-left">Judul Tryout</th>
                      <th className="is-center">Total Attempt</th>
                      <th className="is-center">Analisis</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.popular_tryouts.map((tryout, index) => (
                      <tr key={tryout.tryout_id}>
                        <td>
                          <span className="teacher-rank-badge report-rank-badge is-secondary">{index + 1}</span>
                          <span className="score-primary is-strong">{tryout.title}</span>
                        </td>
                        <td className="is-center report-metric">{tryout.attempt_count}</td>
                        <td className="is-center">
                          <button
                            type="button"
                            className="icon-button"
                            title="Analisis Butir Soal"
                            aria-label={`Analisis Butir Soal ${tryout.title}`}
                            onClick={() =>
                              setAnalysisTryout({
                                id: tryout.tryout_id,
                                title: tryout.title,
                              })
                            }
                          >
                            <IconBarChart size={16} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          </div>

          <div className="report-2-col">

          {/* PENGUASAAN PER MATERI & SUB MATERI */}
          <div className="dashboard-card report-card">
            <div className="card-header">
              <div>
                <h3>Penguasaan per Materi & Sub Materi</h3>
                <p>Topik dengan akurasi terendah untuk prioritas pendalaman materi</p>
              </div>
            </div>
            {(!report.topic_mastery || report.topic_mastery.length === 0) ? (
              <div className="empty-message">Belum ada data jawaban per materi.</div>
            ) : (
              <div className="table-container">
                <table className="score-table is-compact">
                  <thead>
                    <tr>
                      <th className="is-left">Materi / Sub Materi</th>
                      <th className="is-center">Kelas</th>
                      <th className="is-center">Dijawab</th>
                      <th className="is-center">Akurasi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.topic_mastery.map((topic, idx) => (
                      <tr key={`${topic.subject_id}-${topic.kelas}-${topic.materi}-${topic.sub_materi}-${idx}`}>
                        <td>
                          <span className="score-primary is-strong">{topic.materi}</span>
                          <span className="report-subtext">
                            {topic.subject_name}
                            {topic.sub_materi && topic.sub_materi !== "-" ? ` · ${topic.sub_materi}` : ""}
                          </span>
                        </td>
                        <td className="is-center">{topic.kelas}</td>
                        <td className="is-center">{topic.total_answered}</td>
                        <td className="is-center report-metric is-danger">
                          {topic.accuracy_percentage}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* AKTIVITAS LATIHAN MANDIRI (TERPISAH DARI TRYOUT) */}
          <div className="dashboard-card report-card">
            <div className="card-header">
              <div>
                <h3>Aktivitas Latihan Mandiri</h3>
                <p>Partisipasi latihan mandiri (terpisah dari nilai Tryout resmi)</p>
              </div>
            </div>
            <div className="report-card-body">
              <div className="report-practice-kpis">
                <div className="report-practice-kpi">
                  <span className="report-practice-kpi-label">Latihan Diterbitkan</span>
                  <span className="report-practice-kpi-value">
                    {report.practice_summary?.published_count ?? 0}
                  </span>
                </div>
                <div className="report-practice-kpi">
                  <span className="report-practice-kpi-label">Sesi Selesai</span>
                  <span className="report-practice-kpi-value">
                    {report.practice_summary?.completed_attempts ?? 0}
                  </span>
                </div>
              </div>

              {(!report.practice_summary?.top_practices ||
                report.practice_summary.top_practices.length === 0) ? (
                <div className="empty-message">
                  Belum ada sesi latihan mandiri yang selesai pada periode ini.
                </div>
              ) : (
                <div className="table-container">
                  <table className="score-table is-compact">
                    <thead>
                      <tr>
                        <th className="is-left">Paket Latihan</th>
                        <th className="is-center">Sesi</th>
                        <th className="is-center">Rata-rata Akurasi</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.practice_summary.top_practices.map((item) => (
                        <tr key={item.practice_id}>
                          <td>
                            <span className="score-primary is-strong">{item.title}</span>
                            <span className="report-subtext">{item.subject_name}</span>
                          </td>
                          <td className="is-center">{item.attempt_count}</td>
                          <td className="is-center report-metric is-accent">
                            {item.average_accuracy !== null && item.average_accuracy !== undefined
                              ? `${item.average_accuracy}%`
                              : "-"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          </div>

        </>
      )}
      {analysisTryout && (
        <ItemAnalysisModal
          tryoutId={analysisTryout.id}
          title={analysisTryout.title}
          onClose={() => setAnalysisTryout(null)}
        />
      )}
    </>
  );
}

export default AdminReport;
