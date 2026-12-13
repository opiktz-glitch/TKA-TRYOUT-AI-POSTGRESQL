"""Tes integrasi aman untuk Tahap 6 (migrasi v13, moderasi PUBLIC, clone, dan katalog).

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
"""

import unittest
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import inspect

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from auth import hash_password  # noqa: E402
from database import SessionLocal, engine  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v13_content_sharing_and_moderation,
    run_pending_migrations,
)
from models import (  # noqa: E402
    AuditLog,
    ContentShareRequest,
    Notification,
    Organization,
    Question,
    QuestionOption,
    Subject,
    Tryout,
    TryoutQuestion,
    User,
)
from roles import Role  # noqa: E402
from routers.content_sharing import (  # noqa: E402
    SubmitPublicRequest,
    approve_public_request,
    clone_public_content,
    get_public_catalog,
    submit_content_public,
)


class ContentSharingStage6Test(unittest.TestCase):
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

        self.org_a = Organization(
            slug=f"share-a-{self.suffix}",
            name=f"Sekolah Share A {self.suffix}",
            org_type="SCHOOL",
            allow_content_sharing=False,
            is_active=True,
        )
        self.org_b = Organization(
            slug=f"share-b-{self.suffix}",
            name=f"Sekolah Share B {self.suffix}",
            org_type="SCHOOL",
            allow_content_sharing=False,
            is_active=True,
        )
        self.db.add_all([self.org_a, self.org_b])
        self.db.flush()

        self.super_admin = User(
            username=f"sa6_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Super Admin 6",
            role=Role.ADMIN,
            is_super_admin=True,
            is_active=True,
            organization_id=self.org_a.id,
        )
        self.guru_a = User(
            username=f"ga6_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Guru A",
            role=Role.GURU,
            is_active=True,
            organization_id=self.org_a.id,
        )
        self.guru_b = User(
            username=f"gb6_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Guru B",
            role=Role.GURU,
            is_active=True,
            organization_id=self.org_b.id,
        )
        self.db.add_all([self.super_admin, self.guru_a, self.guru_b])
        self.db.flush()

        self.q_a = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Share {self.suffix}",
            question_type="MULTIPLE_CHOICE",
            difficulty="MEDIUM",
            organization_id=self.org_a.id,
            visibility="ORG",
            created_by=self.guru_a.id,
        )
        self.db.add(self.q_a)
        self.db.flush()
        self.db.add(
            QuestionOption(
                question_id=self.q_a.id,
                option_code="A",
                option_text="Opsi A",
                is_correct=True,
            )
        )

        self.tryout_a = Tryout(
            title=f"Tryout Share {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=45,
            total_questions=1,
            created_by=self.guru_a.id,
            organization_id=self.org_a.id,
            visibility="ORG",
            is_active=True,
        )
        self.db.add(self.tryout_a)
        self.db.flush()
        self.db.add(
            TryoutQuestion(
                tryout_id=self.tryout_a.id,
                question_id=self.q_a.id,
                question_number=1,
            )
        )
        self.db.commit()

        self._user_ids = [self.super_admin.id, self.guru_a.id, self.guru_b.id]
        self._org_ids = [self.org_a.id, self.org_b.id]

    def tearDown(self) -> None:
        self.db.rollback()
        cloned_tryout_ids = [
            r[0]
            for r in self.db.query(Tryout.id)
            .filter(Tryout.organization_id.in_(self._org_ids))
            .all()
        ]
        if cloned_tryout_ids:
            self.db.query(TryoutQuestion).filter(
                TryoutQuestion.tryout_id.in_(cloned_tryout_ids)
            ).delete(synchronize_session=False)
            self.db.query(Tryout).filter(Tryout.id.in_(cloned_tryout_ids)).delete(
                synchronize_session=False
            )
        q_ids = [
            r[0]
            for r in self.db.query(Question.id)
            .filter(Question.organization_id.in_(self._org_ids))
            .all()
        ]
        if q_ids:
            self.db.query(QuestionOption).filter(QuestionOption.question_id.in_(q_ids)).delete(
                synchronize_session=False
            )
            self.db.query(Question).filter(Question.id.in_(q_ids)).delete(
                synchronize_session=False
            )
        self.db.query(ContentShareRequest).filter(
            ContentShareRequest.organization_id.in_(self._org_ids)
        ).delete(synchronize_session=False)
        self.db.query(Notification).filter(Notification.user_id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(AuditLog).filter(AuditLog.actor_id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(User).filter(User.id.in_(self._user_ids)).delete(
            synchronize_session=False
        )
        self.db.query(Organization).filter(Organization.id.in_(self._org_ids)).delete(
            synchronize_session=False
        )
        self.db.commit()
        self.db.close()

    def test_v13_idempotent(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 13)
        self.db.commit()
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v13_content_sharing_and_moderation(conn, inspector, tables)
        with engine.connect() as conn:
            self.assertIn("t_content_share_request", set(inspect(conn).get_table_names()))

    def test_submit_approve_catalog_and_clone_flow(self) -> None:
        # 1. allow_content_sharing=False -> ditolak 403
        with self.assertRaises(HTTPException) as ctx_forbid:
            submit_content_public(
                "tryouts",
                self.tryout_a.id,
                SubmitPublicRequest(note="Mohon publikasi"),
                db=self.db,
                current_user=self.guru_a,
            )
        self.assertEqual(ctx_forbid.exception.status_code, 403)

        # 2. Aktifkan allow_content_sharing -> submit berhasil PENDING
        self.org_a.allow_content_sharing = True
        self.db.commit()
        sub_res = submit_content_public(
            "tryouts",
            self.tryout_a.id,
            SubmitPublicRequest(note="Siap dipakai umum"),
            db=self.db,
            current_user=self.guru_a,
        )
        self.assertEqual(sub_res["status"], "PENDING")

        # Sebelum disetujui -> tidak ada di katalog
        cat_before = get_public_catalog(
            content_type="all", subject_id=None, search=self.suffix, db=self.db
        )
        self.assertEqual(cat_before["total"], 0)

        # 3. Super Admin setujui -> visibility PUBLIC & muncul di katalog
        app_res = approve_public_request(
            sub_res["request_id"], db=self.db, current_user=self.super_admin
        )
        self.assertTrue(app_res["success"])
        self.db.refresh(self.tryout_a)
        self.db.refresh(self.q_a)
        self.assertEqual(self.tryout_a.visibility, "PUBLIC")
        self.assertEqual(self.q_a.visibility, "PUBLIC")

        cat_after = get_public_catalog(
            content_type="all", subject_id=None, search=self.suffix, db=self.db
        )
        self.assertEqual(cat_after["total"], 1)
        self.assertEqual(cat_after["items"][0]["id"], self.tryout_a.id)

        # 4. Guru B dari organisasi lain clone tryout PUBLIC ke bank org B
        clone_res = clone_public_content(
            "tryouts",
            self.tryout_a.id,
            db=self.db,
            current_user=self.guru_b,
        )
        self.assertTrue(clone_res["success"])
        cloned_tryout = (
            self.db.query(Tryout).filter(Tryout.id == clone_res["cloned_id"]).first()
        )
        self.assertIsNotNone(cloned_tryout)
        self.assertEqual(cloned_tryout.organization_id, self.org_b.id)
        self.assertEqual(cloned_tryout.visibility, "ORG")
        self.assertEqual(cloned_tryout.source_tryout_id, self.tryout_a.id)
        self.assertFalse(cloned_tryout.is_active)

        cloned_tq = (
            self.db.query(TryoutQuestion)
            .filter(TryoutQuestion.tryout_id == cloned_tryout.id)
            .first()
        )
        self.assertIsNotNone(cloned_tq)
        cloned_q = (
            self.db.query(Question).filter(Question.id == cloned_tq.question_id).first()
        )
        self.assertEqual(cloned_q.organization_id, self.org_b.id)
        self.assertEqual(cloned_q.source_question_id, self.q_a.id)


if __name__ == "__main__":
    unittest.main()
