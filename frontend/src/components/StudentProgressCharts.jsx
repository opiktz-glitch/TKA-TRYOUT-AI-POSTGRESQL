import { useMemo } from "react";
import { formatDate } from "../utils/date";
import "./StudentProgressCharts.css";

function getTopicStatus(acc) {
  if (acc >= 75) return { cls: "is-strong", label: "Kuat" };
  if (acc >= 50) return { cls: "is-mid", label: "Cukup" };
  return { cls: "is-weak", label: "Perlu Latihan" };
}

export default function StudentProgressCharts({ attempts = [], topicWeaknesses = [] }) {
  const timeline = useMemo(() => {
    const valid = attempts
      .filter((a) => a.score !== null && a.score !== undefined)
      .slice()
      .sort((a, b) => {
        const ta = new Date(a.finished_at || a.started_at || 0).getTime();
        const tb = new Date(b.finished_at || b.started_at || 0).getTime();
        return ta - tb;
      });
    return valid.slice(-10);
  }, [attempts]);

  const trendDelta = useMemo(() => {
    if (timeline.length < 2) return null;
    const first = Number(timeline[0].score || 0);
    const last = Number(timeline[timeline.length - 1].score || 0);
    return Math.round((last - first) * 10) / 10;
  }, [timeline]);

  const chartGeometry = useMemo(() => {
    if (timeline.length === 0) return null;
    const width = 460;
    const height = 180;
    const padLeft = 34;
    const padRight = 22;
    const padTop = 22;
    const padBottom = 30;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const maxScore = Math.max(
      100,
      ...timeline.map((item) => Number(item.score || 0))
    );

    const points = timeline.map((item, idx) => {
      const x =
        timeline.length === 1
          ? padLeft + plotW / 2
          : padLeft + (idx / (timeline.length - 1)) * plotW;
      const score = Number(item.score || 0);
      const y = padTop + plotH - (score / maxScore) * plotH;
      return {
        x,
        y,
        score,
        title: item.tryout_title || item.title || "Tryout",
        dateLabel: formatDate(item.finished_at || item.started_at),
      };
    });

    const linePath = points
      .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
      .join(" ");

    const areaPath =
      points.length > 1
        ? `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${(padTop + plotH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(padTop + plotH).toFixed(1)} Z`
        : "";

    return { width, height, padLeft, padRight, padTop, plotH, maxScore, points, linePath, areaPath };
  }, [timeline]);

  const topTopics = useMemo(() => topicWeaknesses.slice(0, 8), [topicWeaknesses]);

  if (timeline.length === 0 && topTopics.length === 0) {
    return null;
  }

  return (
    <div className="student-progress-grid">
      <section className="dashboard-card student-progress-card">
        <div className="card-header">
          <div>
            <h3>Grafik Perkembangan Skor</h3>
            <p>Tren nilai dari {timeline.length} tryout terakhir yang diselesaikan</p>
          </div>
          {trendDelta !== null && (
            <span
              className={`student-trend-badge ${
                trendDelta > 0 ? "is-up" : trendDelta < 0 ? "is-down" : "is-flat"
              }`}
            >
              {trendDelta > 0 ? `+${trendDelta}` : trendDelta} poin
            </span>
          )}
        </div>
        <div className="student-progress-body">
          {!chartGeometry ? (
            <div className="empty-message">Belum ada data skor tryout.</div>
          ) : (
            <div className="student-score-chart-wrap">
              <svg
                viewBox={`0 0 ${chartGeometry.width} ${chartGeometry.height}`}
                className="student-score-svg"
                role="img"
                aria-label="Grafik perkembangan skor tryout"
              >
                {[0, 0.5, 1].map((ratio) => {
                  const y =
                    chartGeometry.padTop +
                    chartGeometry.plotH -
                    ratio * chartGeometry.plotH;
                  const val = Math.round(ratio * chartGeometry.maxScore);
                  return (
                    <g key={ratio}>
                      <line
                        x1={chartGeometry.padLeft}
                        y1={y}
                        x2={chartGeometry.width - chartGeometry.padRight}
                        y2={y}
                        stroke="#e5e7eb"
                        strokeDasharray="3 3"
                      />
                      <text
                        x={chartGeometry.padLeft - 6}
                        y={y + 4}
                        textAnchor="end"
                        className="student-score-axis-label"
                      >
                        {val}
                      </text>
                    </g>
                  );
                })}

                {chartGeometry.areaPath && (
                  <path d={chartGeometry.areaPath} fill="rgba(16, 185, 129, 0.12)" />
                )}

                {chartGeometry.points.length > 1 && (
                  <path
                    d={chartGeometry.linePath}
                    fill="none"
                    stroke="var(--accent, #059669)"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                )}

                {chartGeometry.points.map((p, idx) => {
                  const showDate =
                    idx === 0 ||
                    idx === chartGeometry.points.length - 1 ||
                    chartGeometry.points.length <= 5;
                  return (
                    <g key={`${p.title}-${idx}`}>
                      <circle
                        cx={p.x}
                        cy={p.y}
                        r="4.5"
                        fill="#ffffff"
                        stroke="var(--accent, #059669)"
                        strokeWidth="2.5"
                      >
                        <title>
                          {p.title} ({p.dateLabel}): {p.score}
                        </title>
                      </circle>
                      <text
                        x={p.x}
                        y={Math.max(12, p.y - 9)}
                        textAnchor="middle"
                        className="student-score-point-label"
                      >
                        {p.score}
                      </text>
                      {showDate && (
                        <text
                          x={p.x}
                          y={chartGeometry.height - 8}
                          textAnchor="middle"
                          className="student-score-axis-label"
                        >
                          {p.dateLabel}
                        </text>
                      )}
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
        </div>
      </section>

      <section className="dashboard-card student-progress-card">
        <div className="card-header">
          <div>
            <h3>Visualisasi Penguasaan Topik</h3>
            <p>Akurasi jawaban per materi/sub materi (diurutkan dari yang perlu dilatih)</p>
          </div>
        </div>
        <div className="student-progress-body">
          {topTopics.length === 0 ? (
            <div className="empty-message">
              Belum ada data topik dari soal yang memiliki metadata materi.
            </div>
          ) : (
            <div className="student-topic-bars">
              {topTopics.map((item, idx) => {
                const acc = Math.max(0, Math.min(100, Number(item.accuracy_percentage || 0)));
                const status = getTopicStatus(acc);
                const topicLabel = [item.materi, item.sub_materi].filter(Boolean).join(" · ");
                return (
                  <div
                    key={`${item.subject_id}-${item.materi}-${item.sub_materi || ""}-${idx}`}
                    className="student-topic-bar-item"
                  >
                    <div className="student-topic-bar-header">
                      <span className="student-topic-bar-name" title={topicLabel}>
                        {topicLabel}
                      </span>
                      <span className="student-topic-bar-val">
                        {acc}% · {status.label}
                      </span>
                    </div>
                    <div className="student-topic-bar-track" aria-hidden="true">
                      <div
                        className={`student-topic-bar-fill ${status.cls}`}
                        style={{ width: `${acc}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
