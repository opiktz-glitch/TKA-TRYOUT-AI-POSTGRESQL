"""Tes integrasi aman untuk Tahap 7 (migrasi v14, kuota AI org, opt-out leaderboard, hapus akun).

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
"""

import unittest
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import inspect

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from ai_quota import enforce_ai_daily_quota, get_org_ai_usage_today  # noqa: E402
from auth import hash_password  # noqa: E402
from database import SessionLocal, engine, utc_now  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v14_ai_quota_and_privacy,
    run_pending_migrations,
)
from models import (  # noqa: E402
    AiUsageLog,
    Attempt,
    AuditLog,
    Organization,
    Result,
    Student,
    Subject,
    Tryout,
    User,
)
from roles import Role  # noqa: E402
from routers.auth import (  # noqa: E402
    DeleteMyAccountRequest,
    PrivacyUpdateRequest,
    delete_my_account,
    update_my_privacy,
)
from routers.tryouts import get_tryout_leaderboard  # noqa: E402


class PrivacyQuotaStage7Test(unittest.TestCase):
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
            slug=f"quota-org-{self.suffix}",
            name=f"Sekolah Kuota {self.suffix}",
            org_type="SCHOOL",
            ai_daily_limit=2,
            is_active=True,
        )
        self.db.add(self.org)
        self.db.flush()

        self.super_admin = User(
            username=f"sa7_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Super Admin 7",
            role=Role.ADMIN,
            is_super_admin=True,
            is_active=True,
            organization_id=self.org.id,
        )
        self.guru = User(
            username=f"gur7_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Guru 7",
            role=Role.GURU,
            is_active=True,
            organization_id=self.org.id,
        )
        self.siswa = User(
            username=f"sis7_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Siswa Rahasia 7",
            email=f"sis7_{self.suffix}@example.com",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.org.id,
        )
        self.db.add_all([self.super_admin, self.guru, self.siswa])
        self.db.flush()

        self.student = Student(
            user_id=self.siswa.id,
            student_code=f"S7-{self.suffix}",
            full_name="Siswa Rahasia 7",
        )
        self.db.add(self.student)

        self.tryout = Tryout(
            title=f"Tryout LB {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=30,
            total_questions=1,
            created_by=self.guru.id,
            organization_id=self.org.id,
            is_active=True,
        )
        self.db.add(self.tryout)
        self.db.flush()

        now = utc_now()
        self.attempt = Attempt(
            student_id=self.student.id,
            tryout_id=self.tryout.id,
            organization_id=self.org.id,
            started_at=now,
            finished_at=now,
            status="SUBMITTED",
            score=95.0,
        )
        self.db.add(self.attempt)
        self.db.flush()
        self.db.add(
            Result(
                attempt_id=self.attempt.id,
                score=95.0,
                percentage=95.0,
                total_questions=1,
            )
        )
        self.db.commit()

        self._user_ids = [self.super_admin.id, self.guru.id, self.siswa.id]

    def tearDown(self) -> None:
        self.db.rollback()
        self.db.query(Result).filter(Result.attempt_id == self.attempt.id).delete(
            synchronize_session=False
        )
        self.db.query(Attempt).filter(Attempt.id == self.attempt.id).delete(
            synchronize_session=False
        )
        self.db.query(Tryout).filter(Tryout.id == self.tryout.id).delete(
            synchronize_session=False
        )
        self.db.query(AiUsageLog).filter(AiUsageLog.organization_id == self.org.id).delete(
            synchronize_session=False
        )
        self.db.query(AuditLog).filter(AuditLog.actor_id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(Student).filter(Student.id == self.student.id).delete(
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

    def test_v14_idempotent(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 14)
        self.db.commit()
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v14_ai_quota_and_privacy(conn, inspector, tables)
        with engine.connect() as conn:
            self.assertIn("t_ai_usage_log", set(inspect(conn).get_table_names()))

    def test_ai_quota_leaderboard_opt_out_and_delete_account(self) -> None:
        # 1. Kuota AI harian = 2 -> pemakaian ke-3 ditolak 429
        enforce_ai_daily_quota(self.db, self.guru, action="GENERATE_QUESTION")
        enforce_ai_daily_quota(self.db, self.guru, action="GENERATE_QUESTION")
        self.assertEqual(get_org_ai_usage_today(self.db, self.org.id), 2)

        with self.assertRaises(HTTPException) as ctx_quota:
            enforce_ai_daily_quota(self.db, self.guru, action="GENERATE_QUESTION")
        self.assertEqual(ctx_quota.exception.status_code, 429)

        # Super Admin bebas kuota
        enforce_ai_daily_quota(self.db, self.super_admin, action="GENERATE_QUESTION")

        # 2. Opt-out leaderboard menyamarkan nama siswa untuk siswa lain
        lb_before = get_tryout_leaderboard(
            self.tryout.id, db=self.db, current_user=self.siswa
        )
        self.assertEqual(lb_before["leaderboard"][0]["student_name"], "Siswa Rahasia 7")

        update_my_privacy(
            PrivacyUpdateRequest(leaderboard_opt_out=True),
            current_user=self.siswa,
            db=self.db,
        )
        lb_after = get_tryout_leaderboard(
            self.tryout.id, db=self.db, current_user=self.siswa
        )
        self.assertEqual(
            lb_after["leaderboard"][0]["student_name"], "Peserta (Disamarkan)"
        )

        # 3. Hapus akun mandiri
        from types import SimpleNamespace

        dummy_req = SimpleNamespace(headers={}, client=SimpleNamespace(host="127.0.0.1"))
        del_res = delete_my_account(
            DeleteMyAccountRequest(password="Pass1234!"),
            request=dummy_req,
            current_user=self.siswa,
            db=self.db,
        )
        self.assertTrue(del_res["success"])
        self.db.refresh(self.siswa)
        self.assertFalse(self.siswa.is_active)
        self.assertIsNone(self.siswa.email)
        self.assertEqual(self.siswa.full_name, "Akun Dihapus")


if __name__ == "__main__":
    unittest.main()
