"""Tes Tahap 8: PostgreSQL Row-Level Security (RLS) dan konteks sesi tenant."""

import os
import sys
import unittest
from pathlib import Path
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("ENV_FILE", ".env.test")

from sqlalchemy import inspect, text
from sqlalchemy.exc import ProgrammingError

from database import Base, SessionLocal, engine
from db_migrations import (
    RLS_CONTENT_TABLES,
    RLS_ORG_TABLES,
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v15_postgresql_rls,
    run_pending_migrations,
)
from models import OrgClass, Organization, Question, Subject, User
from roles import Role
from tenant_scope import apply_rls_context
from test_guard import validate_test_environment


class RlsStage8Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_test_environment(BACKEND_DIR)
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            run_pending_migrations(db, engine)
        finally:
            db.close()

        # Pastikan role non-superuser khusus uji RLS tersedia di app_test
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tka_rls_test_role') THEN
                            CREATE ROLE tka_rls_test_role NOLOGIN NOSUPERUSER NOBYPASSRLS;
                        END IF;
                    END
                    $$;
                    """
                )
            )
            conn.execute(text("GRANT USAGE ON SCHEMA public TO tka_rls_test_role"))
            conn.execute(
                text(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tka_rls_test_role"
                )
            )
            conn.execute(
                text(
                    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tka_rls_test_role"
                )
            )

    def setUp(self):
        self.db = SessionLocal()
        self.tag = uuid4().hex[:8]

        self.org_a = Organization(
            slug=f"rls-a-{self.tag}",
            name=f"Sekolah RLS A {self.tag}",
            org_type="SCHOOL",
            join_code=f"RA{self.tag[:6].upper()}",
            is_active=True,
        )
        self.org_b = Organization(
            slug=f"rls-b-{self.tag}",
            name=f"Sekolah RLS B {self.tag}",
            org_type="SCHOOL",
            join_code=f"RB{self.tag[:6].upper()}",
            is_active=True,
        )
        self.db.add_all([self.org_a, self.org_b])
        self.db.flush()

        self.subject = self.db.query(Subject).first()
        if self.subject is None:
            self.subject = Subject(name=f"Matematika RLS {self.tag}")
            self.db.add(self.subject)
            self.db.flush()

        self.user_a = User(
            username=f"rls_a_{self.tag}",
            password_hash="x",
            full_name="User RLS A",
            role=Role.GURU,
            org_role="GURU",
            organization_id=self.org_a.id,
            is_active=True,
        )
        self.super_admin = User(
            username=f"rls_sa_{self.tag}",
            password_hash="x",
            full_name="Super Admin RLS",
            role=Role.ADMIN,
            org_role="ORG_ADMIN",
            organization_id=self.org_a.id,
            is_super_admin=True,
            is_active=True,
        )
        self.db.add_all([self.user_a, self.super_admin])
        self.db.flush()

        self.q_a = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Org A {self.tag}",
            organization_id=self.org_a.id,
            visibility="ORG",
            is_active=True,
        )
        self.q_b_private = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Org B Privat {self.tag}",
            organization_id=self.org_b.id,
            visibility="ORG",
            is_active=True,
        )
        self.q_b_public = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Org B Publik {self.tag}",
            organization_id=self.org_b.id,
            visibility="PUBLIC",
            is_active=True,
        )
        self.cls_a = OrgClass(
            organization_id=self.org_a.id,
            name=f"Kelas A {self.tag}",
            is_active=True,
        )
        self.cls_b = OrgClass(
            organization_id=self.org_b.id,
            name=f"Kelas B {self.tag}",
            is_active=True,
        )
        self.db.add_all(
            [self.q_a, self.q_b_private, self.q_b_public, self.cls_a, self.cls_b]
        )
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        self.db.info.pop("rls_context", None)
        for cls_id in (self.cls_a.id, self.cls_b.id):
            self.db.query(OrgClass).filter(OrgClass.id == cls_id).delete()
        for q_id in (self.q_a.id, self.q_b_private.id, self.q_b_public.id):
            self.db.query(Question).filter(Question.id == q_id).delete()
        for u_id in (self.user_a.id, self.super_admin.id):
            self.db.query(User).filter(User.id == u_id).delete()
        for o_id in (self.org_a.id, self.org_b.id):
            self.db.query(Organization).filter(Organization.id == o_id).delete()
        self.db.commit()
        self.db.close()

    def test_v15_rls_idempotent_and_enabled(self):
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 15)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        with engine.begin() as conn:
            _migrate_v15_postgresql_rls(conn, inspector, tables)
            _migrate_v15_postgresql_rls(conn, inspector, tables)

            for tbl in (*RLS_CONTENT_TABLES, *RLS_ORG_TABLES):
                row = conn.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity "
                        "FROM pg_class WHERE relname = :tbl"
                    ),
                    {"tbl": tbl},
                ).fetchone()
                self.assertIsNotNone(row, f"Tabel {tbl} tidak ditemukan")
                self.assertTrue(row[0], f"RLS belum aktif pada {tbl}")
                self.assertTrue(row[1], f"FORCE RLS belum aktif pada {tbl}")

    def test_rls_isolates_unfiltered_queries_and_blocks_cross_org_writes(self):
        q_ids = (self.q_a.id, self.q_b_private.id, self.q_b_public.id)
        cls_ids = (self.cls_a.id, self.cls_b.id)

        # 1. Sebagai user Org A (role non-superuser): query tanpa filter org
        rls_db = SessionLocal()
        try:
            rls_db.execute(text("SET LOCAL ROLE tka_rls_test_role"))
            apply_rls_context(rls_db, self.user_a)

            visible_q = {
                r[0]
                for r in rls_db.execute(
                    text("SELECT id FROM t_question WHERE id = ANY(:ids)"),
                    {"ids": list(q_ids)},
                ).fetchall()
            }
            self.assertEqual(visible_q, {self.q_a.id, self.q_b_public.id})
            self.assertNotIn(self.q_b_private.id, visible_q)

            visible_cls = {
                r[0]
                for r in rls_db.execute(
                    text("SELECT id FROM t_class WHERE id = ANY(:ids)"),
                    {"ids": list(cls_ids)},
                ).fetchall()
            }
            self.assertEqual(visible_cls, {self.cls_a.id})

            # Tidak boleh UPDATE konten PUBLIC milik Org B
            upd = rls_db.execute(
                text(
                    "UPDATE t_question SET question_text = 'hacked' WHERE id = :qid"
                ),
                {"qid": self.q_b_public.id},
            )
            self.assertEqual(upd.rowcount, 0)

            # Tidak boleh INSERT baris untuk Org B
            with self.assertRaises(ProgrammingError):
                rls_db.execute(
                    text(
                        "INSERT INTO t_class (organization_id, name, is_active) "
                        "VALUES (:org_id, 'Intruder', true)"
                    ),
                    {"org_id": self.org_b.id},
                )
            rls_db.rollback()

            # 2. Pastikan after_begin listener otomatis menerapkan ulang konteks
            # setelah commit/rollback pada sesi yang sama
            rls_db.execute(text("SET LOCAL ROLE tka_rls_test_role"))
            visible_cls_after = {
                r[0]
                for r in rls_db.execute(
                    text("SELECT id FROM t_class WHERE id = ANY(:ids)"),
                    {"ids": list(cls_ids)},
                ).fetchall()
            }
            self.assertEqual(visible_cls_after, {self.cls_a.id})
            rls_db.rollback()

            # 3. Sebagai Super Admin: melihat seluruh organisasi
            rls_db.execute(text("SET LOCAL ROLE tka_rls_test_role"))
            apply_rls_context(rls_db, self.super_admin)

            visible_q_sa = {
                r[0]
                for r in rls_db.execute(
                    text("SELECT id FROM t_question WHERE id = ANY(:ids)"),
                    {"ids": list(q_ids)},
                ).fetchall()
            }
            self.assertEqual(visible_q_sa, set(q_ids))

            visible_cls_sa = {
                r[0]
                for r in rls_db.execute(
                    text("SELECT id FROM t_class WHERE id = ANY(:ids)"),
                    {"ids": list(cls_ids)},
                ).fetchall()
            }
            self.assertEqual(visible_cls_sa, set(cls_ids))
            rls_db.rollback()
        finally:
            rls_db.close()


if __name__ == "__main__":
    unittest.main()
