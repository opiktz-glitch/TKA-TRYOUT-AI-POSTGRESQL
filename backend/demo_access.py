import json
import re

import jwt

from config import ALGORITHM
from roles import Role

_DEMO_ALLOWED_ROUTES = (
    ("GET", re.compile(r"^/api/auth/me$")),
    ("POST", re.compile(r"^/api/auth/logout$")),
    ("GET", re.compile(r"^/api/admin/dashboard-summary$")),
    ("GET", re.compile(r"^/api/admin/live-summary$")),
    ("GET", re.compile(r"^/api/admin/reports/overview$")),
    ("GET", re.compile(r"^/api/subjects(?:/\d+)?$")),
    ("GET", re.compile(r"^/api/questions$")),
    ("GET", re.compile(r"^/api/questions/\d+$")),
    ("GET", re.compile(r"^/api/tryouts$")),
    ("GET", re.compile(r"^/api/tryouts/\d+$")),
    ("GET", re.compile(r"^/api/tryouts/\d+/(?:review|leaderboard|item-analysis)$")),
    ("GET", re.compile(r"^/api/students$")),
    ("GET", re.compile(r"^/api/teachers$")),
    ("GET", re.compile(r"^/api/teacher/scores$")),
    ("GET", re.compile(r"^/api/teacher/reports/\d+$")),
    ("GET", re.compile(r"^/api/practices$")),
    ("GET", re.compile(r"^/api/practices/\d+/(?:review|attempts)$")),
    ("GET", re.compile(r"^/api/practices/question-bank$")),
)

_DEMO_HIDDEN_FIELDS = {
    "active_session_expires_at",
    "active_session_id",
    "attempt_id",
    "auth_provider",
    "created_by",
    "created_by_id",
    "email",
    "explanation",
    "external_subject",
    "is_correct",
    "is_super_admin",
    "org_role",
    "organization_id",
    "password_hash",
    "student_id",
    "teacher_id",
    "user_id",
}

_DEMO_MASKED_VALUES = {
    "class_name": "Kelas Demo",
    "created_by_name": "Pengajar Demo",
    "full_name": "Pengguna Demo",
    "school_name": "Sekolah Demo",
    "student_code": "DEMO-SISWA",
    "student_name": "Siswa Demo",
    "teacher_code": "DEMO-GURU",
    "teacher_name": "Guru Demo",
    "username": "akun-demo",
}


def decode_unverified_token(token: str) -> dict | None:
    try:
        claims = jwt.decode(
            token,
            options={
                "verify_signature": False,
                "verify_exp": False,
                "verify_nbf": False,
            },
            algorithms=[ALGORITHM],
        )
    except jwt.PyJWTError:
        return None

    return claims if isinstance(claims, dict) else None


def request_has_demo_token(token: str | None) -> bool:
    if not token:
        return False
    claims = decode_unverified_token(token)
    return bool(
        claims
        and claims.get("role") == Role.DEMO_VIEWER
        and claims.get("demo") is True
    )


def demo_route_allowed(method: str, path: str) -> bool:
    return any(
        method == allowed_method and route.fullmatch(path)
        for allowed_method, route in _DEMO_ALLOWED_ROUTES
    )


def demo_safe_user_query(db, include_session_fields: bool = False):
    from models import User

    return db.query(User).options(
        demo_safe_user_columns(User, include_session_fields)
    )


def demo_safe_user_columns(user_model, include_session_fields: bool = False):
    from sqlalchemy.orm import load_only

    user_fields = [
        user_model.id,
        user_model.username,
        user_model.full_name,
        user_model.role,
        user_model.is_active,
        user_model.organization_id,
        user_model.is_super_admin,
        user_model.org_role,
        user_model.token_version,
        user_model.email_verified_at,
    ]
    if include_session_fields:
        user_fields.extend(
            [
                user_model.active_session_id,
                user_model.active_session_expires_at,
            ]
        )

    return load_only(*user_fields)


def redact_demo_payload(payload):
    if isinstance(payload, list):
        return [redact_demo_payload(item) for item in payload]

    if isinstance(payload, dict):
        redacted = {}
        for key, value in payload.items():
            if key in _DEMO_HIDDEN_FIELDS:
                continue
            if key == "id" and (
                "student_code" in payload
                or "teacher_code" in payload
                or ("username" in payload and "role" in payload)
            ):
                continue
            if key in _DEMO_MASKED_VALUES:
                redacted[key] = _DEMO_MASKED_VALUES[key]
            else:
                redacted[key] = redact_demo_payload(value)
        return redacted

    return payload


def redact_demo_json(body: bytes) -> bytes:
    payload = json.loads(body)
    return json.dumps(
        redact_demo_payload(payload),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
