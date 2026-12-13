"""Tes integrasi aman untuk Tahap 5 (migrasi v12, kelas, penugasan tryout, jadwal & batas percobaan).

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
"""

from datetime import timedelta
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import inspect

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from auth import hash_password  # noqa: E402
from database import SessionLocal, engine, utc_now  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v12_classes_and_assignments,
    run_pending_migrations,
)
from models import (  # noqa: E402
    Attempt,
    AuditLog,
    ClassMember,
    ClassTeacher,
    OrgClass,
    Organization,
    Question,
    Student,
    Subject,
    Tryout,
    TryoutAssignment,
    TryoutQuestion,
    User,
)
from roles import Role  # noqa: E402
from routers.classes import (  # noqa: E402
    ClassCreateRequest,
    ClassUserIdsRequest,
    TryoutAssignRequest,
    add_class_members,
    assign_class_teachers,
    assign_tryout_to_class,
    create_class,
    get_class_report,
)
from routers.student import get_student_tryouts, start_tryout  # noqa: E402


class ClassesStage5Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        db = SessionLocal()
        try:
            res = run_pending_migrations(db, engine)
            assert res["current_version"] == TARGET_DB_SCHEMA_VERSION
        finally:
            db.close()

    def setUp(self) -> None:
        self.db = SessionLocal()
        self.suffix = uuid4().hex[:8]
        self.subject = self.db.query(Subject).filter(Subject.is_active == True).first()
        self.assertIsNotNone(self.subject)

        self.org = Organization(
            slug=f"cls-org-{self.suffix}",
            name=f"Sekolah Kelas {self.suffix}",
            org_type="SCHOOL",
            is_active=True,
        )
        self.db.add(self.org)
        self.db.flush()

        self.admin = User(
            username=f"adm5_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Admin 5",
            role=Role.ADMIN,
            is_active=True,
            organization_id=self.org.id,
        )
        self.guru = User(
            username=f"gur5_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Guru 5",
            role=Role.GURU,
            is_active=True,
            organization_id=self.org.id,
        )
        self.siswa_in = User(
            username=f"sin5_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Siswa Dalam Kelas",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.org.id,
        )
        self.siswa_out = User(
            username=f"sout5_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Siswa Luar Kelas",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.org.id,
        )
        self.db.add_all([self.admin, self.guru, self.siswa_in, self.siswa_out])
        self.db.flush()

        self.st_in = Student(
            user_id=self.siswa_in.id,
            student_code=f"S5IN-{self.suffix}",
            full_name=self.siswa_in.full_name,
        )
        self.st_out = Student(
            user_id=self.siswa_out.id,
            student_code=f"S5OUT-{self.suffix}",
            full_name=self.siswa_out.full_name,
        )
        self.db.add_all([self.st_in, self.st_out])

        self.question = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Tahap 5 {self.suffix}",
            question_type="MULTIPLE_CHOICE",
            difficulty="EASY",
            organization_id=self.org.id,
            created_by=self.admin.id,
        )
        self.db.add(self.question)
        self.db.flush()

        now = utc_now()
        self.tryout = Tryout(
            title=f"Tryout Kelas {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=30,
            total_questions=1,
            created_by=self.admin.id,
            organization_id=self.org.id,
            is_active=True,
            start_at=now - timedelta(hours=2),
            end_at=now + timedelta(hours=4),
        )
        self.db.add(self.tryout)
        self.db.flush()
        self.db.add(
            TryoutQuestion(
                tryout_id=self.tryout.id,
                question_id=self.question.id,
                question_number=1,
            )
        )
        self.db.commit()

        self._user_ids = [self.admin.id, self.guru.id, self.siswa_in.id, self.siswa_out.id]
        self._student_ids = [self.st_in.id, self.st_out.id]
        self._class_ids: list[int] = []

    def tearDown(self) -> None:
        self.db.rollback()
        self.db.query(Attempt).filter(Attempt.tryout_id == self.tryout.id).delete(
            synchronize_session=False
        )
        self.db.query(TryoutAssignment).filter(
            TryoutAssignment.tryout_id == self.tryout.id
        ).delete(synchronize_session=False)
        self.db.query(TryoutQuestion).filter(
            TryoutQuestion.tryout_id == self.tryout.id
        ).delete(synchronize_session=False)
        self.db.query(Tryout).filter(Tryout.id == self.tryout.id).delete(
            synchronize_session=False
        )
        self.db.query(Question).filter(Question.id == self.question.id).delete(
            synchronize_session=False
        )
        if self._class_ids:
            self.db.query(ClassMember).filter(ClassMember.class_id.in_(self._class_ids)).delete(
                synchronize_session=False
            )
            self.db.query(ClassTeacher).filter(ClassTeacher.class_id.in_(self._class_ids)).delete(
                synchronize_session=False
            )
            self.db.query(OrgClass).filter(OrgClass.id.in_(self._class_ids)).delete(
                synchronize_session=False
            )
        self.db.query(AuditLog).filter(AuditLog.actor_id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(Student).filter(Student.id.in_(self._student_ids)).delete(
            synchronize_session=False
        )
        self.db.query(User).filter(User.id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(Organization).filter(Organization.id == self.org.id).delete(
            synchronize_session=False
        )
        self.db.commit()
        self.db.close()

    def test_v12_idempotent(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 12)
        self.db.commit()
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v12_classes_and_assignments(conn, inspector, tables)
        with engine.connect() as conn:
            tables = set(inspect(conn).get_table_names())
            for tbl in ("t_class", "t_class_member", "t_class_teacher", "t_tryout_assignment"):
                self.assertIn(tbl, tables)

    def test_class_assignment_schedule_and_max_attempts(self) -> None:
        cls = create_class(
            ClassCreateRequest(name="XII IPA 1", academic_year="2026/2027"),
            db=self.db,
            current_user=self.admin,
        )
        self._class_ids.append(cls["id"])

        assign_class_teachers(
            cls["id"],
            ClassUserIdsRequest(user_ids=[self.guru.id]),
            db=self.db,
            current_user=self.admin,
        )
        add_class_members(
            cls["id"],
            ClassUserIdsRequest(user_ids=[self.siswa_in.id]),
            db=self.db,
            current_user=self.guru,
        )

        # Jadwal kelas di luar jendela global tryout ditolak
        now = utc_now()
        with self.assertRaises(HTTPException) as ctx_sched:
            assign_tryout_to_class(
                self.tryout.id,
                TryoutAssignRequest(
                    class_id=cls["id"],
                    start_at=now - timedelta(hours=5),
                    end_at=now + timedelta(hours=1),
                ),
                db=self.db,
                current_user=self.guru,
            )
        self.assertEqual(ctx_sched.exception.status_code, 400)

        # Jadwal kelas valid + max_attempts = 1
        assign_tryout_to_class(
            self.tryout.id,
            TryoutAssignRequest(
                class_id=cls["id"],
                start_at=now - timedelta(minutes=30),
                end_at=now + timedelta(hours=2),
                max_attempts=1,
            ),
            db=self.db,
            current_user=self.guru,
        )

        # Siswa luar kelas tidak melihat tryout di daftar & ditolak saat start
        out_list = get_student_tryouts(db=self.db, current_user=self.siswa_out)
        self.assertFalse(any(t["id"] == self.tryout.id for t in out_list))
        with self.assertRaises(HTTPException) as ctx_out:
            start_tryout(self.tryout.id, db=self.db, current_user=self.siswa_out)
        self.assertEqual(ctx_out.exception.status_code, 403)

        # Siswa dalam kelas melihat tryout & bisa mulai attempt pertama
        in_list = get_student_tryouts(db=self.db, current_user=self.siswa_in)
        self.assertTrue(any(t["id"] == self.tryout.id for t in in_list))
        start_res = start_tryout(self.tryout.id, db=self.db, current_user=self.siswa_in)
        self.assertTrue(start_res["success"])

        # Simulasikan attempt selesai, lalu attempt kedua ditolak (max_attempts = 1)
        attempt = self.db.query(Attempt).filter(Attempt.id == start_res["attempt_id"]).first()
        attempt.status = "SUBMITTED"
        attempt.score = 90.0
        attempt.finished_at = utc_now()
        self.db.commit()

        with self.assertRaises(HTTPException) as ctx_max:
            start_tryout(self.tryout.id, db=self.db, current_user=self.siswa_in)
        self.assertEqual(ctx_max.exception.status_code, 403)

        # Laporan kelas menampilkan nilai siswa
        report = get_class_report(cls["id"], db=self.db, current_user=self.guru)
        self.assertEqual(len(report["rows"]), 1)
        self.assertEqual(report["rows"][0]["score"], 90.0)


if __name__ == "__main__":
    unittest.main()
