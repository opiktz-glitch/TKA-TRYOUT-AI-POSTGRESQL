"""Tes isolasi multi-tenant (Tahap 2) pada database tes terisolasi.

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
Menguji helper `tenant_scope.py`, endpoint lintas organisasi, pembatasan
Super Admin pada pengaturan sistem, status organisasi nonaktif, dan redaksi DEMO_VIEWER.
"""

import unittest
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from database import SessionLocal  # noqa: E402
from demo_access import redact_demo_payload  # noqa: E402
from models import (  # noqa: E402
    Organization,
    Practice,
    Question,
    Subject,
    Tryout,
    User,
)
from roles import Role  # noqa: E402
from routers.questions import get_question  # noqa: E402
from routers.tryouts import get_tryout  # noqa: E402
from routers.users import get_user  # noqa: E402
from tenant_scope import (  # noqa: E402
    apply_org_filter,
    apply_student_content_filter,
    can_manage_content,
    ensure_active_organization,
    is_super_admin,
    require_super_admin,
)


class TenantIsolationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.db = SessionLocal()
        self.suffix = uuid4().hex[:8]
        self._created_question_ids: list[int] = []
        self._created_tryout_ids: list[int] = []
        self._created_practice_ids: list[int] = []
        self._created_user_ids: list[int] = []
        self._created_org_ids: list[int] = []

        self.subject = self.db.query(Subject).filter(Subject.is_active == True).first()
        self.assertIsNotNone(self.subject, "Harus ada minimal 1 mata pelajaran aktif di app_test")

        self.org_a = Organization(
            slug=f"test-org-a-{self.suffix}",
            name=f"Sekolah Test A {self.suffix}",
            org_type="SCHOOL",
            is_active=True,
        )
        self.org_b = Organization(
            slug=f"test-org-b-{self.suffix}",
            name=f"Sekolah Test B {self.suffix}",
            org_type="SCHOOL",
            is_active=True,
        )
        self.org_inactive = Organization(
            slug=f"test-org-off-{self.suffix}",
            name=f"Sekolah Nonaktif {self.suffix}",
            org_type="SCHOOL",
            is_active=False,
        )
        self.db.add_all([self.org_a, self.org_b, self.org_inactive])
        self.db.flush()
        self._created_org_ids.extend([self.org_a.id, self.org_b.id, self.org_inactive.id])

        self.super_admin = User(
            username=f"sa_{self.suffix}",
            password_hash="x",
            full_name="Super Admin Test",
            role=Role.ADMIN,
            is_active=True,
            is_super_admin=True,
            organization_id=self.org_a.id,
        )
        self.admin_a = User(
            username=f"adm_a_{self.suffix}",
            password_hash="x",
            full_name="Admin A",
            role=Role.ADMIN,
            is_active=True,
            is_super_admin=False,
            organization_id=self.org_a.id,
        )
        self.admin_b = User(
            username=f"adm_b_{self.suffix}",
            password_hash="x",
            full_name="Admin B",
            role=Role.ADMIN,
            is_active=True,
            is_super_admin=False,
            organization_id=self.org_b.id,
        )
        self.siswa_a = User(
            username=f"sis_a_{self.suffix}",
            password_hash="x",
            full_name="Siswa A",
            role=Role.SISWA,
            is_active=True,
            is_super_admin=False,
            organization_id=self.org_a.id,
        )
        self.user_off = User(
            username=f"off_{self.suffix}",
            password_hash="x",
            full_name="User Off",
            role=Role.GURU,
            is_active=True,
            is_super_admin=False,
            organization_id=self.org_inactive.id,
        )
        self.db.add_all([self.super_admin, self.admin_a, self.admin_b, self.siswa_a, self.user_off])
        self.db.flush()
        self._created_user_ids.extend(
            [self.super_admin.id, self.admin_a.id, self.admin_b.id, self.siswa_a.id, self.user_off.id]
        )

        self.q_a = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Org A {self.suffix}",
            question_type="MULTIPLE_CHOICE",
            difficulty="EASY",
            organization_id=self.org_a.id,
            visibility="ORG",
            created_by=self.admin_a.id,
        )
        self.q_b = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Org B {self.suffix}",
            question_type="MULTIPLE_CHOICE",
            difficulty="EASY",
            organization_id=self.org_b.id,
            visibility="ORG",
            created_by=self.admin_b.id,
        )
        self.q_public = Question(
            subject_id=self.subject.id,
            question_text=f"Soal Publik {self.suffix}",
            question_type="MULTIPLE_CHOICE",
            difficulty="EASY",
            organization_id=self.org_b.id,
            visibility="PUBLIC",
            created_by=self.admin_b.id,
        )
        self.db.add_all([self.q_a, self.q_b, self.q_public])
        self.db.flush()
        self._created_question_ids.extend([self.q_a.id, self.q_b.id, self.q_public.id])

        self.tryout_a = Tryout(
            title=f"Tryout A {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=60,
            created_by=self.admin_a.id,
            organization_id=self.org_a.id,
            visibility="ORG",
            is_active=True,
        )
        self.tryout_public = Tryout(
            title=f"Tryout Publik {self.suffix}",
            subject_id=self.subject.id,
            duration_minutes=60,
            created_by=self.admin_b.id,
            organization_id=self.org_b.id,
            visibility="PUBLIC",
            is_active=True,
        )
        self.db.add_all([self.tryout_a, self.tryout_public])
        self.db.flush()
        self._created_tryout_ids.extend([self.tryout_a.id, self.tryout_public.id])

        self.practice_a = Practice(
            title=f"Latihan A {self.suffix}",
            subject_id=self.subject.id,
            created_by=self.admin_a.id,
            status="PUBLISHED",
            organization_id=self.org_a.id,
            visibility="ORG",
        )
        self.db.add(self.practice_a)
        self.db.flush()
        self._created_practice_ids.append(self.practice_a.id)
        self.db.commit()

    def tearDown(self) -> None:
        self.db.rollback()
        if self._created_practice_ids:
            self.db.query(Practice).filter(Practice.id.in_(self._created_practice_ids)).delete(synchronize_session=False)
        if self._created_tryout_ids:
            self.db.query(Tryout).filter(Tryout.id.in_(self._created_tryout_ids)).delete(synchronize_session=False)
        if self._created_question_ids:
            self.db.query(Question).filter(Question.id.in_(self._created_question_ids)).delete(synchronize_session=False)
        if self._created_user_ids:
            self.db.query(User).filter(User.id.in_(self._created_user_ids)).delete(synchronize_session=False)
        if self._created_org_ids:
            self.db.query(Organization).filter(Organization.id.in_(self._created_org_ids)).delete(synchronize_session=False)
        self.db.commit()
        self.db.close()

    def test_org_filter_isolates_orgs_and_allows_super_admin(self) -> None:
        a_ids = {
            q.id
            for q in apply_org_filter(self.db.query(Question), Question, self.admin_a)
            .filter(Question.id.in_(self._created_question_ids))
            .all()
        }
        b_ids = {
            q.id
            for q in apply_org_filter(self.db.query(Question), Question, self.admin_b)
            .filter(Question.id.in_(self._created_question_ids))
            .all()
        }
        sa_ids = {
            q.id
            for q in apply_org_filter(self.db.query(Question), Question, self.super_admin)
            .filter(Question.id.in_(self._created_question_ids))
            .all()
        }
        self.assertEqual(a_ids, {self.q_a.id})
        self.assertEqual(b_ids, {self.q_b.id, self.q_public.id})
        self.assertEqual(sa_ids, {self.q_a.id, self.q_b.id, self.q_public.id})

    def test_cross_tenant_router_access_denied(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            get_question(self.q_a.id, db=self.db, current_user=self.admin_b)
        self.assertEqual(ctx.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx:
            get_tryout(self.tryout_a.id, db=self.db, current_user=self.admin_b)
        self.assertEqual(ctx.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx:
            get_user(self.admin_a.id, db=self.db, current_user=self.admin_b)
        self.assertEqual(ctx.exception.status_code, 403)

        # Admin B tidak boleh mengakses akun Super Admin
        with self.assertRaises(HTTPException) as ctx:
            get_user(self.super_admin.id, db=self.db, current_user=self.admin_b)
        self.assertEqual(ctx.exception.status_code, 403)

        # Super Admin bisa melihat data Org A
        q_res = get_question(self.q_a.id, db=self.db, current_user=self.super_admin)
        self.assertEqual(q_res.id, self.q_a.id)

    def test_super_admin_guard_and_content_management(self) -> None:
        self.assertTrue(is_super_admin(self.super_admin))
        self.assertFalse(is_super_admin(self.admin_a))
        self.assertEqual(require_super_admin(self.super_admin).id, self.super_admin.id)

        with self.assertRaises(HTTPException) as ctx:
            require_super_admin(self.admin_a)
        self.assertEqual(ctx.exception.status_code, 403)

        # Konten PUBLIC tidak bisa diubah Admin Organisasi biasa, hanya Super Admin
        self.assertFalse(can_manage_content(self.admin_b, self.q_public))
        self.assertTrue(can_manage_content(self.super_admin, self.q_public))

    def test_platform_user_only_sees_public_content(self) -> None:
        platform_org = (
            self.db.query(Organization).filter(Organization.slug == "platform").first()
        )
        self.assertIsNotNone(platform_org)

        tryout_ids = {
            t.id
            for t in apply_student_content_filter(
                self.db.query(Tryout), Tryout, self.siswa_a, platform_org
            )
            .filter(Tryout.id.in_(self._created_tryout_ids))
            .all()
        }
        self.assertEqual(tryout_ids, {self.tryout_public.id})

    def test_inactive_organization_blocks_member(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            ensure_active_organization(self.db, self.user_off)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_demo_redaction_strips_tenant_and_email_fields(self) -> None:
        redacted = redact_demo_payload(
            {
                "username": "realuser",
                "organization_id": 2,
                "is_super_admin": True,
                "email": "rahasia@example.com",
                "org_role": "ORG_ADMIN",
                "role": "ADMIN",
            }
        )
        self.assertNotIn("organization_id", redacted)
        self.assertNotIn("is_super_admin", redacted)
        self.assertNotIn("email", redacted)
        self.assertNotIn("org_role", redacted)
        self.assertEqual(redacted["username"], "akun-demo")


if __name__ == "__main__":
    unittest.main()
