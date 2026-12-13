import { formatDateTime } from "../../utils/date";

export function ClassDetailPanels({
  activeClass,
  isAdmin,
  detail,
  reportRows,
  students,
  teachers,
  tryouts,
  tryoutAssignments,
  selectedStudentUid,
  selectedTeacherUid,
  assignTryoutId,
  assignStartAt,
  assignEndAt,
  assignMaxAttempts,
  busyKey,
  onSelectStudent,
  onSelectTeacher,
  onAddStudent,
  onRemoveStudent,
  onAddTeacher,
  onRemoveTeacher,
  onAssignTryoutIdChange,
  onAssignStartAtChange,
  onAssignEndAtChange,
  onAssignMaxAttemptsChange,
  onAssignTryout,
  onDeleteAssignment,
}) {
  return (
    <>
      <section className="dashboard-card org-card">
        <h2>Anggota &amp; Pengampu — {activeClass.name}</h2>

        <form onSubmit={onAddStudent} className="org-actions-inline org-desc-gap">
          <select
            aria-label="Pilih siswa"
            value={selectedStudentUid}
            disabled={Boolean(busyKey)}
            onChange={(e) => onSelectStudent(e.target.value)}
          >
            <option value="">-- Pilih siswa untuk ditambahkan --</option>
            {students.map((s) => (
              <option key={s.user_id} value={s.user_id}>
                {s.full_name} ({s.username})
              </option>
            ))}
          </select>
          <button
            type="submit"
            className="primary-button org-btn-sm"
            disabled={Boolean(busyKey)}
          >
            {busyKey === "add-student" ? "Menambahkan..." : "Tambah Siswa"}
          </button>
        </form>

        <div className="org-table-wrap org-desc-gap">
          <table className="score-table">
            <thead>
              <tr>
                <th>Siswa</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>
              {detail.members.length === 0 ? (
                <tr>
                  <td colSpan={2}>Belum ada siswa di kelas ini.</td>
                </tr>
              ) : (
                detail.members.map((m) => (
                  <tr key={m.id}>
                    <td>{m.full_name || m.username}</td>
                    <td>
                      <button
                        type="button"
                        className="secondary-button org-btn-sm"
                        disabled={Boolean(busyKey)}
                        onClick={() => onRemoveStudent(m.id)}
                      >
                        Keluarkan
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {isAdmin && (
          <>
            <form onSubmit={onAddTeacher} className="org-actions-inline org-desc-gap">
              <select
                aria-label="Pilih guru pengampu"
                value={selectedTeacherUid}
                disabled={Boolean(busyKey)}
                onChange={(e) => onSelectTeacher(e.target.value)}
              >
                <option value="">-- Tetapkan guru pengampu --</option>
                {teachers.map((t) => (
                  <option key={t.user_id} value={t.user_id}>
                    {t.full_name} ({t.username})
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="secondary-button org-btn-sm"
                disabled={Boolean(busyKey)}
              >
                Tambah Guru
              </button>
            </form>
            <div className="org-app-meta">
              {detail.teachers.map((t) => (
                <span key={t.id}>
                  {t.full_name || t.username}{" "}
                  <button
                    type="button"
                    className="secondary-button org-btn-sm"
                    aria-label={`Hapus pengampu ${t.full_name || t.username}`}
                    disabled={Boolean(busyKey)}
                    onClick={() => onRemoveTeacher(t.id)}
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </>
        )}
      </section>

      <section className="dashboard-card org-card">
        <h2>Tugaskan Paket Tryout ke {activeClass.name}</h2>
        <form onSubmit={onAssignTryout} className="org-form">
          <div className="form-group">
            <label htmlFor="assign-tryout">Paket Tryout</label>
            <select
              id="assign-tryout"
              value={assignTryoutId}
              disabled={Boolean(busyKey)}
              onChange={(e) => onAssignTryoutIdChange(e.target.value)}
              required
            >
              {tryouts.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </div>
          <div className="org-form-row">
            <div className="form-group">
              <label htmlFor="assign-start">Mulai Kelas (Opsional)</label>
              <input
                id="assign-start"
                type="datetime-local"
                value={assignStartAt}
                disabled={Boolean(busyKey)}
                onChange={(e) => onAssignStartAtChange(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label htmlFor="assign-end">Selesai Kelas (Opsional)</label>
              <input
                id="assign-end"
                type="datetime-local"
                value={assignEndAt}
                disabled={Boolean(busyKey)}
                onChange={(e) => onAssignEndAtChange(e.target.value)}
              />
            </div>
          </div>
          <div className="form-group">
            <label htmlFor="assign-max">Batas Percobaan (Opsional)</label>
            <input
              id="assign-max"
              type="number"
              min="1"
              max="50"
              value={assignMaxAttempts}
              disabled={Boolean(busyKey)}
              onChange={(e) => onAssignMaxAttemptsChange(e.target.value)}
              placeholder="Kosongkan jika tidak dibatasi"
            />
          </div>
          <div className="org-form-actions">
            <button
              type="submit"
              className="primary-button"
              disabled={Boolean(busyKey)}
            >
              {busyKey === "assign-tryout"
                ? "Menyimpan..."
                : "Simpan Penugasan Kelas"}
            </button>
          </div>
        </form>

        {tryoutAssignments.length > 0 && (
          <div className="org-table-wrap org-invite-result">
            <table className="score-table">
              <thead>
                <tr>
                  <th>Kelas</th>
                  <th>Jadwal</th>
                  <th>Maks</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {tryoutAssignments.map((a) => (
                  <tr key={a.id}>
                    <td>{a.class_name}</td>
                    <td>
                      {a.start_at ? formatDateTime(a.start_at) : "Bebas"} —{" "}
                      {a.end_at ? formatDateTime(a.end_at) : "Bebas"}
                    </td>
                    <td>{a.max_attempts ? `${a.max_attempts}x` : "Bebas"}</td>
                    <td>
                      <button
                        type="button"
                        className="secondary-button org-btn-sm"
                        disabled={Boolean(busyKey)}
                        onClick={() => onDeleteAssignment(a.tryout_id, a.id)}
                      >
                        Cabut
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="dashboard-card org-card">
        <h2>Rekap Nilai Kelas</h2>
        {reportRows.length === 0 ? (
          <p className="org-muted">
            Belum ada nilai selesai dari anggota kelas ini.
          </p>
        ) : (
          <div className="org-table-wrap">
            <table className="score-table">
              <thead>
                <tr>
                  <th>Siswa</th>
                  <th>Tryout</th>
                  <th>Nilai</th>
                  <th>Selesai</th>
                </tr>
              </thead>
              <tbody>
                {reportRows.map((row) => (
                  <tr key={row.attempt_id}>
                    <td>{row.student_name}</td>
                    <td>{row.tryout_title}</td>
                    <td>{row.score ?? "-"}</td>
                    <td>{formatDateTime(row.finished_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
