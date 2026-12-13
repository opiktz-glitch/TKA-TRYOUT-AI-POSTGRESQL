import tempfile
import unittest
from pathlib import Path

from test_guard import validate_test_environment


class TestGuardTests(unittest.TestCase):
    def test_rejects_non_test_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                validate_test_environment(Path(tmp), ".env")

    def test_rejects_missing_env_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                validate_test_environment(Path(tmp), ".env.test")

    def test_rejects_same_db_as_default_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env").write_text(
                "DATABASE_URL=postgresql://u:p@ep-prod.neon.tech/neondb\n",
                encoding="utf-8",
            )
            (root / ".env.test").write_text(
                "DATABASE_URL=postgresql://u2:p2@ep-prod.neon.tech/neondb\n"
                "TEST_DATABASE_CONFIRMED=true\n",
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                validate_test_environment(root, ".env.test")

    def test_rejects_unconfirmed_non_test_db_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env.test").write_text(
                "DATABASE_URL=postgresql://u:p@ep-branch.neon.tech/neondb\n",
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                validate_test_environment(root, ".env.test")

    def test_accepts_isolated_confirmed_test_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env").write_text(
                "DATABASE_URL=postgresql://u:p@ep-prod.neon.tech/neondb\n",
                encoding="utf-8",
            )
            (root / ".env.test").write_text(
                "DATABASE_URL=postgresql://u:p@ep-test-branch.neon.tech/neondb\n"
                "TEST_DATABASE_CONFIRMED=true\n",
                encoding="utf-8",
            )
            env_name, summary = validate_test_environment(root, ".env.test")
            self.assertEqual(env_name, ".env.test")
            self.assertEqual(summary, "ep-test-branch.neon.tech/neondb")


if __name__ == "__main__":
    unittest.main()
