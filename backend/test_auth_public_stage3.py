"""Tes integrasi aman untuk Tahap 3 (migrasi v10, auth publik, email outbox, refresh token).

Wajib dijalankan dengan ENV_FILE=.env.test (divalidasi oleh test_guard).
"""

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import inspect, text

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from auth import hash_password, hash_token  # noqa: E402
from database import SessionLocal, engine  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v10_auth_email_and_sessions,
    run_pending_migrations,
)
from dependencies import get_current_user  # noqa: E402
from models import (  # noqa: E402
    AuditLog,
    EmailOutbox,
    EmailVerificationToken,
    Organization,
    RefreshToken,
    Student,
    User,
)
from routers.auth import (  # noqa: E402
    forgot_password,
    login,
    refresh_access_token,
    register_public,
    reset_password,
    verify_email,
)
from schemas import (  # noqa: E402
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from tenant_scope import require_verified_email  # noqa: E402


def _fake_request(ip: str = "127.0.0.1"):
    return SimpleNamespace(
        headers={"user-agent": "unittest-stage3"},
        client=SimpleNamespace(host=ip),
    )


class AuthPublicStage3Test(unittest.TestCase):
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
        self.email = f"pub_{self.suffix}@example.com"
        self._user_ids: list[int] = []

    def tearDown(self) -> None:
        self.db.rollback()
        if self._user_ids:
            self.db.query(AuditLog).filter(AuditLog.actor_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
            self.db.query(EmailVerificationToken).filter(
                EmailVerificationToken.user_id.in_(self._user_ids)
            ).delete(synchronize_session=False)
            self.db.query(RefreshToken).filter(
                RefreshToken.user_id.in_(self._user_ids)
            ).delete(synchronize_session=False)
            self.db.query(Student).filter(Student.user_id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
            self.db.query(User).filter(User.id.in_(self._user_ids)).delete(
                synchronize_session=False
            )
        self.db.query(EmailOutbox).filter(EmailOutbox.to_email == self.email).delete(
            synchronize_session=False
        )
        self.db.commit()
        self.db.close()

    def test_v10_idempotent(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 10)
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v10_auth_email_and_sessions(conn, inspector, tables)
        with engine.connect() as conn:
            tables = set(inspect(conn).get_table_names())
            for tbl in (
                "t_email_verification_token",
                "t_email_outbox",
                "t_refresh_token",
            ):
                self.assertIn(tbl, tables)

    def test_register_verify_login_refresh_and_reset_flow(self) -> None:
        req = _fake_request(ip=f"10.0.0.{int(self.suffix[:2], 16) % 200 + 1}")
        res = asyncio.run(
            register_public(
                RegisterRequest(
                    full_name="Siswa Publik Uji",
                    email=self.email,
                    password="Password123!",
                    agree_terms=True,
                ),
                req,
                db=self.db,
            )
        )
        self.assertTrue(res["success"])
        self.assertFalse(res["email_verified"])

        user = self.db.query(User).filter(User.email == self.email).first()
        self.assertIsNotNone(user)
        self._user_ids.append(user.id)
        self.assertIsNone(user.email_verified_at)

        platform_org = (
            self.db.query(Organization).filter(Organization.slug == "platform").first()
        )
        self.assertEqual(user.organization_id, platform_org.id)

        outbox = (
            self.db.query(EmailOutbox)
            .filter(EmailOutbox.to_email == self.email, EmailOutbox.template == "VERIFY_EMAIL")
            .first()
        )
        self.assertIsNotNone(outbox)
        raw_verify_token = outbox.payload["action_url"].split("token=")[-1]

        # Belum verifikasi email -> ditolak require_verified_email
        with self.assertRaises(HTTPException) as ctx:
            require_verified_email(user)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(ctx.exception.detail["code"], "EMAIL_NOT_VERIFIED")

        # Verifikasi email
        v_res = verify_email(VerifyEmailRequest(token=raw_verify_token), db=self.db)
        self.assertTrue(v_res["success"])
        self.db.refresh(user)
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(require_verified_email(user).id, user.id)

        # Login memakai email (case-insensitive)
        login_res = login(
            LoginRequest(username=self.email.upper(), password="Password123!"),
            req,
            db=self.db,
        )
        self.assertTrue(login_res.success)
        self.assertIsNotNone(login_res.access_token)
        self.assertIsNotNone(login_res.refresh_token)

        # Refresh token rotation + reuse ditolak
        ref_res = refresh_access_token(
            RefreshTokenRequest(refresh_token=login_res.refresh_token),
            req,
            db=self.db,
        )
        self.assertTrue(ref_res.success)
        self.assertNotEqual(ref_res.refresh_token, login_res.refresh_token)
        with self.assertRaises(HTTPException) as ctx_old:
            refresh_access_token(
                RefreshTokenRequest(refresh_token=login_res.refresh_token),
                req,
                db=self.db,
            )
        self.assertEqual(ctx_old.exception.status_code, 401)

        # Lupa password -> reset password -> token lama invalid
        fp_res = asyncio.run(
            forgot_password(
                ForgotPasswordRequest(email=self.email),
                req,
                db=self.db,
            )
        )
        self.assertTrue(fp_res["success"])
        fp_outbox = (
            self.db.query(EmailOutbox)
            .filter(EmailOutbox.to_email == self.email, EmailOutbox.template == "RESET_PASSWORD")
            .first()
        )
        self.assertIsNotNone(fp_outbox)
        raw_reset_token = fp_outbox.payload["action_url"].split("token=")[-1]

        rp_res = reset_password(
            ResetPasswordRequest(token=raw_reset_token, new_password="NewPassword456!"),
            db=self.db,
        )
        self.assertTrue(rp_res["success"])

        # Access token & refresh token lama harus ditolak
        with self.assertRaises(HTTPException) as ctx_jwt:
            get_current_user(token=ref_res.access_token, db=self.db)
        self.assertEqual(ctx_jwt.exception.status_code, 401)
        with self.assertRaises(HTTPException) as ctx_ref:
            refresh_access_token(
                RefreshTokenRequest(refresh_token=ref_res.refresh_token),
                req,
                db=self.db,
            )
        self.assertEqual(ctx_ref.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
