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
    _migrate_v17_question_code,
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
    CloneContentRequest,
    SubmitPublicRequest,
    approve_public_request,
    clone_public_content,
    get_cloned_catalog_sources,
    get_public_catalog,
    preview_public_catalog_item,
    submit_content_public,
)
from routers.questions import (  # noqa: E402
    BulkDeleteRequest,
    bulk_delete_questions,
    create_question,
    delete_question,
    find_duplicates,
)
from schemas import QuestionCreate, QuestionOptionCreate  # noqa: E402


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
        self.assertEqual(cat_after["items"][0]["organization_id"], self.org_a.id)

        # 3b. Pratinjau soal paket PUBLIC oleh Guru B
        preview_res = preview_public_catalog_item(
            "tryouts", self.tryout_a.id, db=self.db, current_user=self.guru_b
        )
        self.assertEqual(preview_res["total_questions"], 1)
        self.assertEqual(preview_res["questions"][0]["id"], self.q_a.id)
        self.assertEqual(len(preview_res["questions"][0]["options"]), 1)

        # 4. Guru B dari organisasi lain clone tryout PUBLIC (selektif + draf)
        with self.assertRaises(HTTPException) as ctx_empty:
            clone_public_content(
                "tryouts",
                self.tryout_a.id,
                payload=CloneContentRequest(question_ids=[999999999]),
                db=self.db,
                current_user=self.guru_b,
            )
        self.assertEqual(ctx_empty.exception.status_code, 400)

        clone_res = clone_public_content(
            "tryouts",
            self.tryout_a.id,
            payload=CloneContentRequest(
                question_ids=[self.q_a.id],
                save_questions_as_draft=True,
            ),
            db=self.db,
            current_user=self.guru_b,
        )
        self.assertTrue(clone_res["success"])
        self.assertEqual(clone_res["cloned_questions"], 1)
        self.assertTrue(clone_res["questions_as_draft"])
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
        self.assertFalse(cloned_q.is_active)
        self.assertTrue(bool(cloned_q.question_code))

        # 5. Self-clone oleh Guru A ditolak 400
        with self.assertRaises(HTTPException) as ctx_self:
            clone_public_content(
                "tryouts",
                self.tryout_a.id,
                payload=CloneContentRequest(question_ids=[self.q_a.id]),
                db=self.db,
                current_user=self.guru_a,
            )
        self.assertEqual(ctx_self.exception.status_code, 400)

        # 6. Salin ulang paket yang sama oleh Guru B ditolak 409 jika allow_duplicate=False
        with self.assertRaises(HTTPException) as ctx_dup:
            clone_public_content(
                "tryouts",
                self.tryout_a.id,
                payload=CloneContentRequest(
                    question_ids=[self.q_a.id], allow_duplicate=False
                ),
                db=self.db,
                current_user=self.guru_b,
            )
        self.assertEqual(ctx_dup.exception.status_code, 409)

        # 7. get_cloned_catalog_sources & target_mode=BANK_ONLY (tanpa buat paket draf)
        sources = get_cloned_catalog_sources(db=self.db, current_user=self.guru_b)
        self.assertIn(self.tryout_a.id, sources["tryout_ids"])

        bank_res = clone_public_content(
            "tryouts",
            self.tryout_a.id,
            payload=CloneContentRequest(
                question_ids=[self.q_a.id],
                save_questions_as_draft=True,
                target_mode="BANK_ONLY",
            ),
            db=self.db,
            current_user=self.guru_b,
        )
        self.assertIsNone(bank_res["cloned_id"])
        self.assertEqual(bank_res["target_mode"], "BANK_ONLY")
        self.assertEqual(bank_res["cloned_questions"], 1)
        bank_q = (
            self.db.query(Question)
            .filter(Question.id == bank_res["cloned_question_ids"][0])
            .first()
        )
        self.assertIsNotNone(bank_q)
        self.assertNotEqual(bank_q.question_code, cloned_q.question_code)

    def test_v17_question_code_uniqueness_and_single_delete_draft(self) -> None:
        """Kode soal unik per organisasi (multi-tenant) & hapus satuan soal di tryout draf."""
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 17)
        self.db.commit()
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v17_question_code(conn, inspector, tables)

        code_val = f"TST-{self.suffix.upper()}"
        opts = [
            QuestionOptionCreate(option_code="A", option_text="Satu", is_correct=True),
            QuestionOptionCreate(option_code="B", option_text="Dua", is_correct=False),
            QuestionOptionCreate(option_code="C", option_text="Tiga", is_correct=False),
            QuestionOptionCreate(option_code="D", option_text="Empat", is_correct=False),
        ]
        q1 = create_question(
            QuestionCreate(
                subject_id=self.subject.id,
                question_code=code_val,
                question_text=f"Soal Unik 1 {self.suffix}",
                options=opts,
            ),
            db=self.db,
            current_user=self.guru_a,
        )
        self.assertEqual(q1.question_code, code_val)

        # Kode sama di organisasi yang sama -> 409 Conflict
        with self.assertRaises(HTTPException) as ctx_dup_code:
            create_question(
                QuestionCreate(
                    subject_id=self.subject.id,
                    question_code=code_val.lower(),
                    question_text=f"Soal Unik 2 {self.suffix}",
                    options=opts,
                ),
                db=self.db,
                current_user=self.guru_a,
            )
        self.assertEqual(ctx_dup_code.exception.status_code, 409)

        # Kode sama di organisasi berbeda (multi-tenant) -> diizinkan
        q_org_b = create_question(
            QuestionCreate(
                subject_id=self.subject.id,
                question_code=code_val,
                question_text=f"Soal Org B {self.suffix}",
                options=opts,
            ),
            db=self.db,
            current_user=self.guru_b,
        )
        self.assertEqual(q_org_b.question_code, code_val)

        # Tautkan q1 ke tryout draf lalu hapus satuan -> harus berhasil permanen
        draft_t = Tryout(
            title=f"Draft Single Del {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=30,
            total_questions=1,
            created_by=self.guru_a.id,
            organization_id=self.org_a.id,
            visibility="ORG",
            is_active=False,
        )
        self.db.add(draft_t)
        self.db.flush()
        self.db.add(
            TryoutQuestion(tryout_id=draft_t.id, question_id=q1.id, question_number=1)
        )
        self.db.commit()

        res_del = delete_question(q1.id, db=self.db, current_user=self.guru_a)
        self.assertTrue(res_del["success"])
        self.assertIsNone(self.db.query(Question).filter(Question.id == q1.id).first())
        self.db.refresh(draft_t)
        self.assertEqual(draft_t.total_questions, 0)

    def test_duplicate_deletion_on_draft_tryout(self) -> None:
        """Soal kembar yang hanya terhubung ke tryout draf harus bisa dihapus permanen."""
        dup_q = Question(
            subject_id=self.subject.id,
            question_text=self.q_a.question_text,
            question_type="MULTIPLE_CHOICE",
            difficulty="MEDIUM",
            organization_id=self.org_a.id,
            visibility="ORG",
            created_by=self.guru_a.id,
            is_active=True,
        )
        self.db.add(dup_q)
        self.db.flush()
        self.db.add(
            QuestionOption(
                question_id=dup_q.id,
                option_code="A",
                option_text="Opsi A",
                is_correct=True,
            )
        )

        draft_tryout = Tryout(
            title=f"Draft Dup {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=30,
            total_questions=1,
            created_by=self.guru_a.id,
            organization_id=self.org_a.id,
            visibility="ORG",
            is_active=False,
        )
        self.db.add(draft_tryout)
        self.db.flush()
        self.db.add(
            TryoutQuestion(
                tryout_id=draft_tryout.id,
                question_id=dup_q.id,
                question_number=1,
            )
        )
        self.db.commit()

        dup_res = find_duplicates(db=self.db, current_user=self.guru_a)
        all_dup_ids = [q["id"] for grp in dup_res for q in grp]
        self.assertIn(dup_q.id, all_dup_ids)

        # Hapus duplikat dengan ID bertipe int (seperti yang dikirim frontend)
        del_res = bulk_delete_questions(
            BulkDeleteRequest(question_ids=[dup_q.id]),
            db=self.db,
            current_user=self.guru_a,
        )
        self.assertIn("1 soal berhasil dihapus", del_res["message"])

        # Pastikan benar-benar terhapus dan tidak lagi muncul di find_duplicates
        self.assertIsNone(
            self.db.query(Question).filter(Question.id == dup_q.id).first()
        )
        self.db.refresh(draft_tryout)
        self.assertEqual(draft_tryout.total_questions, 0)

        dup_after = find_duplicates(db=self.db, current_user=self.guru_a)
        after_ids = [q["id"] for grp in dup_after for q in grp]
        self.assertNotIn(dup_q.id, after_ids)


if __name__ == "__main__":
    unittest.main()
