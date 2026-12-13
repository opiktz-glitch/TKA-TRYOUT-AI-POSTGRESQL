import { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useAuth } from "../auth/AuthContext";
import { ROLES } from "../constants/roles";
import {
  addClassMembers,
  assignClassTeachers,
  assignTryoutToClass,
  createClass,
  deleteClass,
  deleteTryoutAssignment,
  getClassMembers,
  getClassReport,
  getClasses,
  getStudentProfiles,
  getTeacherProfiles,
  getTryoutAssignments,
  getTryouts,
  removeClassMember,
  removeClassTeacher,
} from "../services/api";
import { IconGraduationCap } from "../components/Icons";
import { ClassDetailPanels } from "../components/classes/ClassDetailPanels";
import "./OrganizationManagement.css";

function ClassManagement() {
  const { user } = useAuth();
  const isAdmin = user?.role === ROLES.ADMIN;

  const [classes, setClasses] = useState([]);
  const [selectedClassId, setSelectedClassId] = useState(null);
  const [detail, setDetail] = useState({ members: [], teachers: [] });
  const [reportRows, setReportRows] = useState([]);
  const [students, setStudents] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [tryouts, setTryouts] = useState([]);
  const [tryoutAssignments, setTryoutAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState("");
  const [deleteTargetClass, setDeleteTargetClass] = useState(null);

  const [newClassName, setNewClassName] = useState("");
  const [newAcademicYear, setNewAcademicYear] = useState("");
  const [selectedStudentUid, setSelectedStudentUid] = useState("");
  const [selectedTeacherUid, setSelectedTeacherUid] = useState("");

  const [assignTryoutId, setAssignTryoutId] = useState("");
  const [assignStartAt, setAssignStartAt] = useState("");
  const [assignEndAt, setAssignEndAt] = useState("");
  const [assignMaxAttempts, setAssignMaxAttempts] = useState("");

  const fetchBaseState = useCallback(async () => {
    const [clsRows, stuRows, tryoutRows] = await Promise.all([
      getClasses(),
      getStudentProfiles(),
      getTryouts(),
    ]);
    const tRows = isAdmin ? await getTeacherProfiles() : [];
    return {
      classes: Array.isArray(clsRows) ? clsRows : [],
      students: Array.isArray(stuRows) ? stuRows : [],
      tryouts: Array.isArray(tryoutRows) ? tryoutRows : [],
      teachers: Array.isArray(tRows) ? tRows : [],
    };
  }, [isAdmin]);

  const applyBaseState = useCallback((next) => {
    setClasses(next.classes);
    setStudents(next.students);
    setTryouts(next.tryouts);
    setTeachers(next.teachers);
    setAssignTryoutId((prev) =>
      prev || (next.tryouts.length > 0 ? String(next.tryouts[0].id) : "")
    );
    setSelectedClassId((prev) =>
      prev || (next.classes.length > 0 ? next.classes[0].id : null)
    );
  }, []);

  const loadBase = useCallback(async () => {
    try {
      const next = await fetchBaseState();
      applyBaseState(next);
    } catch (err) {
      toast.error(err.message || "Gagal memuat data kelas.");
    }
  }, [applyBaseState, fetchBaseState]);

  const loadSelectedDetail = useCallback(async (classId) => {
    if (!classId) {
      setDetail({ members: [], teachers: [] });
      setReportRows([]);
      return;
    }
    try {
      const [memRes, repRes] = await Promise.all([
        getClassMembers(classId),
        getClassReport(classId),
      ]);
      setDetail({
        members: memRes?.members || [],
        teachers: memRes?.teachers || [],
      });
      setReportRows(repRes?.rows || []);
    } catch (err) {
      toast.error(err.message || "Gagal memuat detail kelas.");
    }
  }, []);

  const loadAssignmentsForTryout = useCallback(async (tryoutId) => {
    if (!tryoutId) {
      setTryoutAssignments([]);
      return;
    }
    try {
      const rows = await getTryoutAssignments(Number(tryoutId));
      setTryoutAssignments(Array.isArray(rows) ? rows : []);
    } catch {
      setTryoutAssignments([]);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchBaseState()
      .then((next) => {
        if (active) applyBaseState(next);
      })
      .catch((err) => {
        if (active) toast.error(err.message || "Gagal memuat data kelas.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [applyBaseState, fetchBaseState]);

  useEffect(() => {
    let active = true;
    if (!selectedClassId) return undefined;
    Promise.all([getClassMembers(selectedClassId), getClassReport(selectedClassId)])
      .then(([memRes, repRes]) => {
        if (!active) return;
        setDetail({
          members: memRes?.members || [],
          teachers: memRes?.teachers || [],
        });
        setReportRows(repRes?.rows || []);
      })
      .catch((err) => {
        if (active) toast.error(err.message || "Gagal memuat detail kelas.");
      });
    return () => {
      active = false;
    };
  }, [selectedClassId]);

  useEffect(() => {
    let active = true;
    if (!assignTryoutId) return undefined;
    getTryoutAssignments(Number(assignTryoutId))
      .then((rows) => {
        if (active) setTryoutAssignments(Array.isArray(rows) ? rows : []);
      })
      .catch(() => {
        if (active) setTryoutAssignments([]);
      });
    return () => {
      active = false;
    };
  }, [assignTryoutId]);

  useEffect(() => {
    if (!deleteTargetClass) return undefined;
    function onKeyDown(e) {
      if (e.key === "Escape" && !busyKey) setDeleteTargetClass(null);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [deleteTargetClass, busyKey]);

  const runAction = async (key, action, fallbackError) => {
    if (busyKey) return;
    setBusyKey(key);
    try {
      await action();
    } catch (err) {
      toast.error(err.message || fallbackError);
    } finally {
      setBusyKey("");
    }
  };

  const handleCreateClass = (e) => {
    e.preventDefault();
    if (!newClassName.trim()) return;
    runAction(
      "create-class",
      async () => {
        const created = await createClass({
          name: newClassName.trim(),
          academic_year: newAcademicYear.trim() || null,
        });
        toast.success("Kelas berhasil dibuat.");
        setNewClassName("");
        setNewAcademicYear("");
        setSelectedClassId(created.id);
        await loadBase();
      },
      "Gagal membuat kelas."
    );
  };

  const handleConfirmDeleteClass = () => {
    if (!deleteTargetClass) return;
    const targetId = deleteTargetClass.id;
    runAction(
      `delete-class-${targetId}`,
      async () => {
        await deleteClass(targetId);
        toast.success("Kelas dihapus.");
        setDeleteTargetClass(null);
        if (selectedClassId === targetId) {
          setSelectedClassId(null);
          setDetail({ members: [], teachers: [] });
          setReportRows([]);
        }
        await loadBase();
      },
      "Gagal menghapus kelas."
    );
  };

  const handleAddStudent = (e) => {
    e.preventDefault();
    if (!selectedClassId || !selectedStudentUid) return;
    runAction(
      "add-student",
      async () => {
        await addClassMembers(selectedClassId, [Number(selectedStudentUid)]);
        toast.success("Siswa ditambahkan ke kelas.");
        setSelectedStudentUid("");
        await Promise.all([loadBase(), loadSelectedDetail(selectedClassId)]);
      },
      "Gagal menambahkan siswa."
    );
  };

  const handleAddTeacher = (e) => {
    e.preventDefault();
    if (!selectedClassId || !selectedTeacherUid) return;
    runAction(
      "add-teacher",
      async () => {
        await assignClassTeachers(selectedClassId, [Number(selectedTeacherUid)]);
        toast.success("Guru pengampu ditambahkan.");
        setSelectedTeacherUid("");
        await Promise.all([loadBase(), loadSelectedDetail(selectedClassId)]);
      },
      "Gagal menambahkan guru."
    );
  };

  const handleAssignTryout = (e) => {
    e.preventDefault();
    if (!selectedClassId || !assignTryoutId) return;
    runAction(
      "assign-tryout",
      async () => {
        await assignTryoutToClass(Number(assignTryoutId), {
          class_id: selectedClassId,
          start_at: assignStartAt ? new Date(assignStartAt).toISOString() : null,
          end_at: assignEndAt ? new Date(assignEndAt).toISOString() : null,
          max_attempts: assignMaxAttempts ? Number(assignMaxAttempts) : null,
        });
        toast.success("Tryout berhasil ditugaskan ke kelas.");
        setAssignStartAt("");
        setAssignEndAt("");
        setAssignMaxAttempts("");
        await loadAssignmentsForTryout(assignTryoutId);
      },
      "Gagal menugaskan tryout."
    );
  };

  const activeClass = classes.find((c) => c.id === selectedClassId) || null;

  return (
    <div className="org-page">
      <div className="page-header">
        <div>
          <h1>Kelas &amp; Penugasan Tryout</h1>
          <p className="page-subtitle">
            Kelola kelas, anggota siswa, guru pengampu, dan penugasan jadwal
            tryout per kelas.
          </p>
        </div>
      </div>

      {loading ? (
        <div className="dashboard-card org-card">Memuat data kelas...</div>
      ) : (
        <div className="org-split-layout">
          <div className="org-list">
            {isAdmin && (
              <section className="dashboard-card org-card">
                <h2>Buat Kelas Baru</h2>
                <form onSubmit={handleCreateClass} className="org-form">
                  <div className="org-form-row">
                    <div className="form-group">
                      <label htmlFor="cls-name">Nama Kelas</label>
                      <input
                        id="cls-name"
                        type="text"
                        value={newClassName}
                        disabled={busyKey === "create-class"}
                        onChange={(e) => setNewClassName(e.target.value)}
                        placeholder="Contoh: XII IPA 1"
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label htmlFor="cls-year">Tahun Ajaran</label>
                      <input
                        id="cls-year"
                        type="text"
                        value={newAcademicYear}
                        disabled={busyKey === "create-class"}
                        onChange={(e) => setNewAcademicYear(e.target.value)}
                        placeholder="2026/2027"
                      />
                    </div>
                  </div>
                  <div className="org-form-actions">
                    <button
                      type="submit"
                      className="primary-button"
                      disabled={busyKey === "create-class"}
                    >
                      {busyKey === "create-class" ? "Menambahkan..." : "Tambah Kelas"}
                    </button>
                  </div>
                </form>
              </section>
            )}

            <section className="dashboard-card org-card">
              <h2>Daftar Kelas ({classes.length})</h2>
              {classes.length === 0 ? (
                <div className="org-empty-state">
                  <span className="org-empty-icon" aria-hidden="true">
                    <IconGraduationCap size={18} />
                  </span>
                  <p className="org-empty-title">Belum ada kelas</p>
                  <p className="org-muted">
                    Tambahkan kelas baru di atas untuk mulai mengatur siswa dan penugasan tryout.
                  </p>
                </div>
              ) : (
                <div className="org-list">
                  {classes.map((cls) => (
                    <article key={cls.id} className="org-app-item">
                      <div className="org-app-item-head">
                        <button
                          type="button"
                          className={`org-tab-btn ${selectedClassId === cls.id ? "active" : ""}`}
                          onClick={() => setSelectedClassId(cls.id)}
                        >
                          {cls.name}{" "}
                          {cls.academic_year ? `(${cls.academic_year})` : ""}
                        </button>
                        {isAdmin && (
                          <button
                            type="button"
                            className="secondary-button org-btn-sm"
                            disabled={Boolean(busyKey)}
                            onClick={() => setDeleteTargetClass(cls)}
                          >
                            Hapus
                          </button>
                        )}
                      </div>
                      <div className="org-app-meta">
                        <span>{cls.member_count} siswa</span>
                        <span>{cls.teacher_count} guru pengampu</span>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </div>

          <div className="org-list">
            {activeClass ? (
              <ClassDetailPanels
                activeClass={activeClass}
                isAdmin={isAdmin}
                detail={detail}
                reportRows={reportRows}
                students={students}
                teachers={teachers}
                tryouts={tryouts}
                tryoutAssignments={tryoutAssignments}
                selectedStudentUid={selectedStudentUid}
                selectedTeacherUid={selectedTeacherUid}
                assignTryoutId={assignTryoutId}
                assignStartAt={assignStartAt}
                assignEndAt={assignEndAt}
                assignMaxAttempts={assignMaxAttempts}
                busyKey={busyKey}
                onSelectStudent={setSelectedStudentUid}
                onSelectTeacher={setSelectedTeacherUid}
                onAddStudent={handleAddStudent}
                onRemoveStudent={(memberId) =>
                  runAction(
                    `rm-student-${memberId}`,
                    async () => {
                      await removeClassMember(activeClass.id, memberId);
                      toast.success("Siswa dikeluarkan dari kelas.");
                      await Promise.all([
                        loadBase(),
                        loadSelectedDetail(activeClass.id),
                      ]);
                    },
                    "Gagal mengeluarkan siswa."
                  )
                }
                onAddTeacher={handleAddTeacher}
                onRemoveTeacher={(teacherId) =>
                  runAction(
                    `rm-teacher-${teacherId}`,
                    async () => {
                      await removeClassTeacher(activeClass.id, teacherId);
                      toast.success("Guru pengampu dihapus dari kelas.");
                      await Promise.all([
                        loadBase(),
                        loadSelectedDetail(activeClass.id),
                      ]);
                    },
                    "Gagal menghapus guru pengampu."
                  )
                }
                onAssignTryoutIdChange={setAssignTryoutId}
                onAssignStartAtChange={setAssignStartAt}
                onAssignEndAtChange={setAssignEndAt}
                onAssignMaxAttemptsChange={setAssignMaxAttempts}
                onAssignTryout={handleAssignTryout}
                onDeleteAssignment={(tryoutId, assignmentId) =>
                  runAction(
                    `rm-assign-${assignmentId}`,
                    async () => {
                      await deleteTryoutAssignment(tryoutId, assignmentId);
                      toast.success("Penugasan dihapus.");
                      await loadAssignmentsForTryout(assignTryoutId);
                    },
                    "Gagal mencabut penugasan."
                  )
                }
              />
            ) : (
              <section className="dashboard-card org-card">
                <div className="org-empty-state">
                  <span className="org-empty-icon" aria-hidden="true">
                    <IconGraduationCap size={18} />
                  </span>
                  <p className="org-empty-title">Pilih kelas untuk dikelola</p>
                  <p className="org-muted">
                    Pilih salah satu kelas di panel kiri untuk melihat anggota, guru pengampu, penugasan tryout, dan rekap nilai.
                  </p>
                </div>
              </section>
            )}
          </div>
        </div>
      )}

      {deleteTargetClass && (
        <div
          className="modal-overlay"
          onClick={() => {
            if (!busyKey) setDeleteTargetClass(null);
          }}
        >
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-class-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h2 id="delete-class-modal-title">Hapus Kelas</h2>
              <p>
                Hapus kelas <strong>{deleteTargetClass.name}</strong> beserta
                seluruh penugasan tryout-nya?
              </p>
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="secondary-button"
                autoFocus
                disabled={Boolean(busyKey)}
                onClick={() => setDeleteTargetClass(null)}
              >
                Batal
              </button>
              <button
                type="button"
                className="primary-button"
                disabled={Boolean(busyKey)}
                onClick={handleConfirmDeleteClass}
              >
                {busyKey ? "Menghapus..." : "Ya, Hapus Kelas"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ClassManagement;
