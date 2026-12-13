"""Helper penomoran / kode soal unik per organisasi (multi-tenant)."""

import re

from fastapi import HTTPException
from models import Question, Subject
from sqlalchemy import func
from sqlalchemy.orm import Session

_CODE_ALLOWED_RE = re.compile(r"^[A-Z0-9._-]+$")
_PREFIX_CLEAN_RE = re.compile(r"[^A-Z0-9]+")


def normalize_question_code(raw_code: str | None) -> str | None:
    if raw_code is None:
        return None
    cleaned = re.sub(r"\s+", "-", raw_code.strip().upper())
    if not cleaned:
        return None
    if len(cleaned) > 40:
        raise HTTPException(
            status_code=400,
            detail="Kode soal maksimal 40 karakter.",
        )
    if not _CODE_ALLOWED_RE.match(cleaned):
        raise HTTPException(
            status_code=400,
            detail="Kode soal hanya boleh berisi huruf, angka, tanda hubung (-), garis bawah (_), atau titik (.).",
        )
    return cleaned


def ensure_unique_question_code(
    db: Session,
    organization_id: int | None,
    question_code: str | None,
    *,
    exclude_question_id: int | None = None,
) -> None:
    if not question_code:
        return
    q = db.query(Question.id).filter(
        func.lower(Question.question_code) == question_code.lower()
    )
    if organization_id is not None:
        q = q.filter(Question.organization_id == organization_id)
    else:
        q = q.filter(Question.organization_id.is_(None))
    if exclude_question_id is not None:
        q = q.filter(Question.id != exclude_question_id)
    if q.first() is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Kode soal '{question_code}' sudah digunakan di organisasi Anda. "
                "Gunakan kode/nomor soal yang berbeda."
            ),
        )


def generate_next_question_code(
    db: Session,
    subject_id: int,
    organization_id: int | None,
    *,
    reserved_codes: set[str] | None = None,
) -> str:
    subj_code = (
        db.query(Subject.code).filter(Subject.id == subject_id).scalar()
        or "SOAL"
    )
    prefix = _PREFIX_CLEAN_RE.sub("", str(subj_code).upper())[:12] or "SOAL"
    pattern = f"{prefix}-%"

    q = db.query(Question.question_code).filter(
        Question.question_code.isnot(None),
        func.upper(Question.question_code).like(pattern),
    )
    if organization_id is not None:
        q = q.filter(Question.organization_id == organization_id)
    else:
        q = q.filter(Question.organization_id.is_(None))

    existing_upper: set[str] = {
        str(row[0]).upper() for row in q.all() if row and row[0]
    }
    if reserved_codes:
        existing_upper.update(c.upper() for c in reserved_codes if c)

    max_num = 0
    prefix_dash = f"{prefix}-"
    for code in existing_upper:
        if code.startswith(prefix_dash):
            suffix = code[len(prefix_dash):]
            if suffix.isdigit():
                val = int(suffix)
                if val > max_num:
                    max_num = val

    candidate_num = max_num + 1
    while True:
        candidate = f"{prefix}-{candidate_num:04d}"
        if candidate.upper() not in existing_upper:
            if reserved_codes is not None:
                reserved_codes.add(candidate.upper())
            return candidate
        candidate_num += 1
