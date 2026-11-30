import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.orm import aliased

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from demo_access import (
    demo_route_allowed,
    demo_safe_user_columns,
    demo_safe_user_query,
    redact_demo_payload,
    request_has_demo_token,
)
from auth import create_demo_access_token
from models import User
from roles import Role


class TestDemoAccessPolicy(unittest.TestCase):
    def test_demo_allowlist_requires_exact_read_route(self):
        self.assertTrue(demo_route_allowed("GET", "/api/questions"))
        self.assertTrue(demo_route_allowed("GET", "/api/tryouts/12/review"))
        self.assertFalse(demo_route_allowed("POST", "/api/questions"))
        self.assertFalse(demo_route_allowed("GET", "/api/questions/find-duplicates"))
        self.assertFalse(demo_route_allowed("GET", "/api/questions/12/image"))

    def test_demo_token_role_is_detected_without_authenticating_it(self):
        demo_token = jwt.encode(
            {"sub": "demo", "role": Role.DEMO_VIEWER, "demo": True},
            "unit-test-key",
            algorithm="HS256",
        )
        missing_demo_flag = jwt.encode(
            {"sub": "demo", "role": Role.DEMO_VIEWER},
            "unit-test-key",
            algorithm="HS256",
        )
        non_demo_role = jwt.encode(
            {"sub": "admin", "role": Role.ADMIN, "demo": True},
            "unit-test-key",
            algorithm="HS256",
        )
        regular_token = jwt.encode(
            {"sub": "admin", "role": Role.ADMIN},
            "unit-test-key",
            algorithm="HS256",
        )

        self.assertTrue(request_has_demo_token(demo_token))
        self.assertFalse(request_has_demo_token(missing_demo_flag))
        self.assertFalse(request_has_demo_token(non_demo_role))
        self.assertFalse(request_has_demo_token(regular_token))
        self.assertFalse(request_has_demo_token("not-a-token"))

    def test_demo_tokens_use_separate_secret(self):
        demo_secret = "a-distinct-demo-secret-with-32-chars"
        with patch("auth.DEMO_SECRET_KEY", demo_secret):
            token = create_demo_access_token(
                {"sub": "demo", "role": Role.DEMO_VIEWER, "demo": True}
            )

        payload = jwt.decode(token, demo_secret, algorithms=["HS256"])
        self.assertEqual(payload["role"], Role.DEMO_VIEWER)
        self.assertTrue(payload["demo"])
        with self.assertRaises(jwt.InvalidSignatureError):
            jwt.decode(token, "not-the-demo-secret", algorithms=["HS256"])

    def test_demo_user_query_does_not_select_password_hash_or_session_data(self):
        engine = create_engine("sqlite://")
        with Session(engine) as db:
            statement = demo_safe_user_query(db).statement
            sql = str(statement.compile(engine))
            user_alias = aliased(User)
            alias_statement = (
                db.query(user_alias)
                .options(demo_safe_user_columns(user_alias))
                .statement
            )
            alias_sql = str(alias_statement.compile(engine))

        self.assertIn("username", sql)
        self.assertNotIn("password_hash", sql)
        self.assertNotIn("active_session_id", sql)
        self.assertIn("username", alias_sql)
        self.assertNotIn("password_hash", alias_sql)

    def test_demo_payload_redacts_identity_and_answer_keys(self):
        payload = {
            "id": 41,
            "user_id": 82,
            "role": Role.DEMO_VIEWER,
            "student_name": "Nama Siswa",
            "student_code": "NIS-123",
            "username": "real.user",
            "school_name": "Sekolah Asli",
            "questions": [
                {
                    "question_text": "Pertanyaan",
                    "explanation": "Pembahasan",
                    "options": [
                        {"option_code": "A", "is_correct": True},
                    ],
                },
            ],
        }

        redacted = redact_demo_payload(payload)

        self.assertEqual(redacted["student_name"], "Siswa Demo")
        self.assertEqual(redacted["student_code"], "DEMO-SISWA")
        self.assertEqual(redacted["username"], "akun-demo")
        self.assertEqual(redacted["school_name"], "Sekolah Demo")
        self.assertNotIn("id", redacted)
        self.assertNotIn("user_id", redacted)
        self.assertNotIn("id", redact_demo_payload({
            "id": 5,
            "username": "demo",
            "role": Role.DEMO_VIEWER,
        }))
        self.assertNotIn("explanation", redacted["questions"][0])
        self.assertNotIn("is_correct", redacted["questions"][0]["options"][0])


if __name__ == "__main__":
    unittest.main()
