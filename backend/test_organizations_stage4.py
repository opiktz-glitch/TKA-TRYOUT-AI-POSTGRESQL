"""Tes integrasi aman untuk Tahap 4 (migrasi v11, organisasi, pengajuan, gabung, undangan, anggota).

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
"""

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import inspect

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from auth import hash_password  # noqa: E402
from database import SessionLocal, engine, utc_now  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v11_org_invites_and_metadata,
    run_pending_migrations,
)
from demo_access import demo_route_allowed  # noqa: E402
from models import (  # noqa: E402
    AuditLog,
    EmailOutbox,
    JoinRequest,
    OrgApplication,
    OrgInvite,
    Organization,
    Student,
    Teacher,
    User,
)
from roles import Role  # noqa: E402
from routers.organizations import (  # noqa: E402
    InviteAcceptRequest,
    InviteCreateRequest,
    JoinOrganizationRequest,
    MemberUpdateRequest,
    OrgApplicationCreateRequest,
    accept_org_invite,
    approve_join_request,
    approve_org_application,
    create_org_invite,
    join_organization_by_code,
    leave_organization,
    submit_org_application,
    update_org_member,
)


def _fake_request(ip: str = "127.0.0.1"):
    return SimpleNamespace(
        headers={"user-agent": "unittest-stage4"},
        client=SimpleNamespace(host=ip),
    )


class OrganizationsStage4Test(unittest.TestCase):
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
        self.platform_org = (
            self.db.query(Organization).filter(Organization.slug == "platform").first()
        )
        self.assertIsNotNone(self.platform_org)

        self.super_admin = User(
            username=f"sa4_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Super Admin 4",
            role=Role.ADMIN,
            is_super_admin=True,
            is_active=True,
            organization_id=self.platform_org.id,
            email=f"sa4_{self.suffix}@example.com",
            email_verified_at=utc_now(),
        )
        self.applicant = User(
            username=f"app4_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Pemohon Sekolah",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.platform_org.id,
            email=f"app4_{self.suffix}@example.com",
            email_verified_at=utc_now(),
        )
        self.siswa = User(
            username=f"sis4_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Siswa Umum 4",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.platform_org.id,
            email=f"sis4_{self.suffix}@example.com",
            email_verified_at=utc_now(),
        )
        self.guru_candidate = User(
            username=f"gur4_{self.suffix}",
            password_hash=hash_password("Pass1234!"),
            full_name="Calon Guru 4",
            role=Role.SISWA,
            is_active=True,
            organization_id=self.platform_org.id,
            email=f"gur4_{self.suffix}@example.com",
            email_verified_at=None,  # belum verifikasi
        )
        self.db.add_all([self.super_admin, self.applicant, self.siswa, self.guru_candidate])
        self.db.commit()

        self._user_ids = [
            self.super_admin.id,
            self.applicant.id,
            self.siswa.id,
            self.guru_candidate.id,
        ]
        self._cleanup_emails = [self.applicant.email, self.guru_candidate.email]
        self._created_org_ids: list[int] = []
        self.db.commit()

    def tearDown(self) -> None:
        self.db.rollback()
        if self._user_ids:
            self.db.query(AuditLog).filter(AuditLog.actor_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
            self.db.query(JoinRequest).filter(JoinRequest.user_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
            self.db.query(OrgApplication).filter(
                OrgApplication.applicant_user_id.in_(self._user_ids)
            ).delete(synchronize_session=False)
            self.db.query(Student).filter(Student.user_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
            self.db.query(Teacher).filter(Teacher.user_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
        if self._created_org_ids:
            self.db.query(OrgInvite).filter(
                OrgInvite.organization_id.in_(self._created_org_ids)
            ).delete(synchronize_session=False)
        if self._user_ids:
            self.db.query(User).filter(User.id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
        if self._created_org_ids:
            self.db.query(Organization).filter(
                Organization.id.in_(self._created_org_ids)
            ).delete(synchronize_session=False)
        self.db.query(EmailOutbox).filter(
            EmailOutbox.to_email.in_(self._cleanup_emails)
        ).delete(synchronize_session=False)
        self.db.commit()
        self.db.close()

    def test_v11_idempotent_and_demo_blocked(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 11)
        self.db.commit()
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v11_org_invites_and_metadata(conn, inspector, tables)
        with engine.connect() as conn:
            self.assertIn("t_org_invite", set(inspect(conn).get_table_names()))

        self.assertFalse(demo_route_allowed("GET", "/api/moderation/org-applications"))
        self.assertFalse(demo_route_allowed("GET", "/api/org/join-requests"))
        self.assertFalse(demo_route_allowed("GET", "/api/org/invites"))
        self.assertFalse(demo_route_allowed("GET", "/api/organizations"))

    def test_org_application_join_invite_and_role_guards(self) -> None:
        req = _fake_request(ip=f"10.1.0.{int(self.suffix[:2], 16) % 200 + 1}")

        # 1. Pengajuan organisasi -> disetujui Super Admin
        app_res = asyncio.run(
            submit_org_application(
                OrgApplicationCreateRequest(
                    org_name=f"SMP Nusantara {self.suffix}",
                    org_type="SCHOOL",
                    city="Bandung",
                    whatsapp="081234567890",
                    estimated_members=120,
                    confirm_min_age_18=True,
                ),
                req,
                db=self.db,
                current_user=self.applicant,
            )
        )
        self.assertEqual(app_res["status"], "PENDING")

        approve_res = approve_org_application(
            app_res["id"], db=self.db, current_user=self.super_admin
        )
        self.assertTrue(approve_res["success"])
        org_id = approve_res["organization_id"]
        self._created_org_ids.append(org_id)
        join_code = approve_res["join_code"]

        self.db.refresh(self.applicant)
        self.assertEqual(self.applicant.organization_id, org_id)
        self.assertEqual(self.applicant.role, Role.ADMIN)

        # Admin terakhir tidak boleh turun peran atau keluar
        with self.assertRaises(HTTPException) as ctx_last:
            update_org_member(
                self.applicant.id,
                MemberUpdateRequest(role=Role.SISWA),
                db=self.db,
                current_user=self.applicant,
            )
        self.assertEqual(ctx_last.exception.status_code, 400)
        with self.assertRaises(HTTPException) as ctx_leave:
            leave_organization(db=self.db, current_user=self.applicant)
        self.assertEqual(ctx_leave.exception.status_code, 400)

        # 2. Siswa gabung via kode (APPROVAL) -> disetujui Admin org
        jr_res = join_organization_by_code(
            JoinOrganizationRequest(join_code=join_code),
            req,
            db=self.db,
            current_user=self.siswa,
        )
        self.assertEqual(jr_res["status"], "PENDING")
        approve_join_request(
            jr_res["join_request_id"], db=self.db, current_user=self.applicant
        )
        self.db.refresh(self.siswa)
        self.assertEqual(self.siswa.organization_id, org_id)

        # 3. Undangan GURU wajib email terverifikasi & cocok
        inv = create_org_invite(
            InviteCreateRequest(role=Role.GURU, invited_email=self.guru_candidate.email),
            db=self.db,
            current_user=self.applicant,
        )
        # Belum verifikasi email -> ditolak 403
        with self.assertRaises(HTTPException) as ctx_unv:
            accept_org_invite(
                InviteAcceptRequest(token=inv["invite_token"]),
                db=self.db,
                current_user=self.guru_candidate,
            )
        self.assertEqual(ctx_unv.exception.status_code, 403)

        # Setelah verifikasi email -> berhasil jadi GURU + profil Teacher dibuat
        self.guru_candidate.email_verified_at = utc_now()
        self.db.commit()
        acc_res = accept_org_invite(
            InviteAcceptRequest(token=inv["invite_token"]),
            db=self.db,
            current_user=self.guru_candidate,
        )
        self.assertTrue(acc_res["success"])
        self.assertEqual(acc_res["role"], Role.GURU)
        teacher_profile = (
            self.db.query(Teacher)
            .filter(Teacher.user_id == self.guru_candidate.id)
            .first()
        )
        self.assertIsNotNone(teacher_profile)

        # 4. Siswa keluar -> kembali ke Platform
        leave_res = leave_organization(db=self.db, current_user=self.siswa)
        self.assertEqual(leave_res["organization_id"], self.platform_org.id)


if __name__ == "__main__":
    unittest.main()
