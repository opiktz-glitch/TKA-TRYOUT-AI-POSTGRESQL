import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from db_migrations import (
    TARGET_DB_SCHEMA_VERSION,
    get_schema_status,
    run_pending_migrations,
)
from models import AppSetting, Base


class TestDbMigrations(unittest.TestCase):
    def test_schema_status_and_idempotent_upgrade_on_sqlite(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(bind=engine)

        with Session(engine) as db:
            status_before = get_schema_status(db)
            self.assertEqual(status_before["current_version"], 0)
            self.assertEqual(status_before["target_version"], TARGET_DB_SCHEMA_VERSION)
            self.assertTrue(status_before["needs_update"])
            self.assertGreater(len(status_before["pending_migrations"]), 0)

            result = run_pending_migrations(db, engine)
            self.assertEqual(result["current_version"], TARGET_DB_SCHEMA_VERSION)
            self.assertEqual(result["updated_from"], 0)
            self.assertEqual(
                result["applied_versions"],
                list(range(1, TARGET_DB_SCHEMA_VERSION + 1)),
            )

            status_after = get_schema_status(db)
            self.assertEqual(status_after["current_version"], TARGET_DB_SCHEMA_VERSION)
            self.assertFalse(status_after["needs_update"])
            self.assertEqual(status_after["pending_migrations"], [])

            # Re-running when up to date is a no-op
            second_run = run_pending_migrations(db, engine)
            self.assertEqual(second_run["applied_versions"], [])

            # Verify indexes exist on t_question_option
            inspector = inspect(engine)
            indexes = {idx["name"] for idx in inspector.get_indexes("t_question_option")}
            self.assertIn("ix_t_question_option_question_id", indexes)


if __name__ == "__main__":
    unittest.main()
