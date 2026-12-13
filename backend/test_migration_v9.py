"""Tes integrasi aman untuk migrasi v9 (fondasi multi-tenant).

Wajib dijalankan dengan ENV_FILE=.env.test agar hanya menyentuh database tes
terisolasi (divalidasi oleh test_guard.validate_test_environment).
"""

import unittest
from pathlib import Path

from sqlalchemy import inspect, text

from test_guard import validate_test_environment

validate_test_environment(Path(__file__).resolve().parent)

from database import SessionLocal, engine  # noqa: E402
from db_migrations import (  # noqa: E402
    TARGET_DB_SCHEMA_VERSION,
    _migrate_v9_multi_tenant_foundation,
    get_current_schema_version,
    run_pending_migrations,
)


BACKFILLED_TABLES = (
    "t_user",
    "t_question",
    "t_tryout",
    "t_practice",
    "t_attempt",
    "t_practice_attempt",
    "t_student_bookmark",
    "t_audit_log",
)


class MigrationV9Test(unittest.TestCase):
    def test_v9_migration_backfill_and_idempotency(self) -> None:
        self.assertGreaterEqual(TARGET_DB_SCHEMA_VERSION, 9)

        with engine.connect() as conn:
            before_counts = {
                tbl: conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()
                for tbl in BACKFILLED_TABLES
            }

        db = SessionLocal()
        try:
            result = run_pending_migrations(db, engine)
            self.assertEqual(result["current_version"], TARGET_DB_SCHEMA_VERSION)
            self.assertEqual(get_current_schema_version(db), TARGET_DB_SCHEMA_VERSION)
        finally:
            db.close()

        # Jalankan ulang fungsi migrasi v9 secara langsung untuk memastikan idempoten
        with engine.begin() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            _migrate_v9_multi_tenant_foundation(conn, inspector, tables)

        with engine.connect() as conn:
            inspector = inspect(conn)
            table_names = set(inspector.get_table_names())
            for expected_table in ("t_organization", "t_join_request", "t_org_application"):
                self.assertIn(expected_table, table_names)

            # Seed organisasi bawaan harus ada
            platform_id = conn.execute(
                text("SELECT id FROM t_organization WHERE slug = 'platform'")
            ).scalar_one_or_none()
            school_id = conn.execute(
                text("SELECT id FROM t_organization WHERE slug = 'sekolah-utama'")
            ).scalar_one_or_none()
            self.assertIsNotNone(platform_id)
            self.assertIsNotNone(school_id)

            # Jumlah baris lama tidak boleh berkurang/hilang
            for tbl in BACKFILLED_TABLES:
                after_count = conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()
                self.assertEqual(
                    after_count,
                    before_counts[tbl],
                    msg=f"Jumlah baris {tbl} berubah setelah migrasi v9",
                )
                null_org_count = conn.execute(
                    text(f"SELECT COUNT(*) FROM {tbl} WHERE organization_id IS NULL")
                ).scalar_one()
                self.assertEqual(
                    null_org_count,
                    0,
                    msg=f"Masih ada organization_id NULL di {tbl}",
                )

            # Admin utama yang sudah ada harus bertanda is_super_admin = TRUE
            non_super_admins = conn.execute(
                text(
                    "SELECT COUNT(*) FROM t_user WHERE UPPER(role) = 'ADMIN' AND is_super_admin = FALSE"
                )
            ).scalar_one()
            self.assertEqual(non_super_admins, 0)


if __name__ == "__main__":
    unittest.main()
