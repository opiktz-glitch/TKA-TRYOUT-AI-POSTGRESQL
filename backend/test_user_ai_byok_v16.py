"""Tes BYOK AI Pribadi per User (Mode Hibrida default kuota 0) & migrasi v16."""

import os
import sys
import unittest
from pathlib import Path
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("ENV_FILE", ".env.test")

from fastapi import HTTPException
from sqlalchemy import inspect

import ai_providers
from ai_quota import enforce_ai_daily_quota, get_org_ai_usage_today
from database import Base, SessionLocal, engine
from db_migrations import (
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v16_user_ai_config,
    run_pending_migrations,
)
from models import AiUsageLog, Organization, User, UserAiConfig
from roles import Role
from test_guard import validate_test_environment


class UserAiByokV16Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_test_environment(BACKEND_DIR)
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            run_pending_migrations(db, engine)
        finally:
            db.close()

    def setUp(self):
        self.db = SessionLocal()
        self.tag = uuid4().hex[:8]
        self.org = Organization(
            slug=f"byok-{self.tag}",
            name=f"Sekolah BYOK {self.tag}",
            org_type="SCHOOL",
            join_code=f"BK{self.tag[:6].upper()}",
            ai_daily_limit=None,  # default 0
            is_active=True,
        )
        self.db.add(self.org)
        self.db.flush()

        self.guru = User(
            username=f"guru_byok_{self.tag}",
            password_hash="x",
            full_name="Guru BYOK",
            role=Role.GURU,
            org_role="GURU",
            organization_id=self.org.id,
            is_active=True,
        )
        self.db.add(self.guru)
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        self.db.info.pop("ai_config_override", None)
        self.db.query(UserAiConfig).filter(UserAiConfig.user_id == self.guru.id).delete()
        self.db.query(AiUsageLog).filter(AiUsageLog.organization_id == self.org.id).delete()
        self.db.query(User).filter(User.id == self.guru.id).delete()
        self.db.query(Organization).filter(Organization.id == self.org.id).delete()
        self.db.commit()
        self.db.close()

    def test_v16_idempotent(self):
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 16)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        with engine.begin() as conn:
            _migrate_v16_user_ai_config(conn, inspector, tables)
            _migrate_v16_user_ai_config(conn, inspector, tables)

    def test_hybrid_byok_default_zero_quota(self):
        # 1. Tanpa BYOK & ai_daily_limit=None (default 0) -> 403
        with self.assertRaises(HTTPException) as ctx:
            enforce_ai_daily_quota(self.db, self.guru, action="GENERATE")
        self.assertEqual(ctx.exception.status_code, 403)

        # 2. Simpan AI pribadi (BYOK) -> lolos tanpa memotong kuota organisasi
        ai_providers.save_user_ai_config(
            self.db,
            self.guru.id,
            preset="GEMINI",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            model="gemini-2.5-flash",
            api_key="test-personal-key-123456",
            allow_local=True,
        )
        mode = enforce_ai_daily_quota(self.db, self.guru, action="GENERATE")
        self.assertEqual(mode, "USER_BYOK")
        resolved = ai_providers.get_unified_ai_config(self.db)
        self.assertEqual(resolved["api_key"], "test-personal-key-123456")
        self.assertEqual(get_org_ai_usage_today(self.db, self.org.id), 0)

        # 3. Hapus AI pribadi + beri kuota organisasi = 1 -> panggilan ke-1 lolos, ke-2 429
        ai_providers.delete_user_ai_config(self.db, self.guru.id)
        self.org.ai_daily_limit = 1
        self.db.commit()

        mode_plat = enforce_ai_daily_quota(self.db, self.guru, action="GENERATE")
        self.assertEqual(mode_plat, "PLATFORM_QUOTA")
        self.assertEqual(get_org_ai_usage_today(self.db, self.org.id), 1)

        with self.assertRaises(HTTPException) as ctx429:
            enforce_ai_daily_quota(self.db, self.guru, action="GENERATE")
        self.assertEqual(ctx429.exception.status_code, 429)


if __name__ == "__main__":
    unittest.main()
