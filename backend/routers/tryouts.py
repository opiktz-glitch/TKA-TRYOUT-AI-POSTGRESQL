from datetime import datetime, timezone
import math

from attempt_utils import compute_attempt_numbers
from audit_log import record_audit_log
from database import get_db
from dependencies import require_role, get_current_user
from fastapi import APIRouter, Depends, HTTPException
import models
from roles import Role
from tenant_scope import (
    apply_org_filter,
    can_manage_content,
    ensure_same_org_or_super_admin,
    get_user_org_id,
    is_super_admin,
    resolve_write_org_id,
)
from models import (
    Answer,
    Attempt,
    Question,
    QuestionOption,
    Subject,
    Tryout,
    TryoutQuestion,
    User,
    Student,
    Result,
)
from pydantic import BaseModel, Field
import schemas
from schemas import TryoutCreate, TryoutUpdate
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/api/tryouts",
    tags=["Tryouts"]
)


ALLOWED_DIFFICULTIES = [
    "EASY",
    "MEDIUM",
    "HARD"
]


# =========================================================
# VALIDASI DATA TRYOUT
# =========================================================

def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _to_iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat()


def _normalize_access_code(code: str | None) -> str | None:
    if code is None:
        return None
    cleaned = code.strip()
    return cleaned or None


def validate_tryout_data(data):

    if not data.title or not data.title.strip():
        raise HTTPException(
            status_code=400,
            detail="Judul tryout wajib diisi"
        )

    if data.duration_minutes <= 0:
        raise HTTPException(
            status_code=400,
            detail="Durasi harus lebih dari 0 menit"
        )

    if data.max_score <= 0:
        raise HTTPException(
            status_code=400,
            detail="Nilai maksimal harus lebih dari 0"
        )

    if (
        data.difficulty is not None
        and len(data.difficulty.strip()) > 150
    ):
        raise HTTPException(
            status_code=400,
            detail="Keterangan maksimal 150 karakter"
        )

    question_ids = set()
    question_numbers = set()

    for item in data.questions:

        # Cek soal duplikat
        if item.question_id in question_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Soal ID {item.question_id} "
                    "dipilih lebih dari sekali"
                )
            )

        question_ids.add(item.question_id)

        # Cek nomor soal duplikat
        if item.question_number in question_numbers:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Nomor soal {item.question_number} "
                    "digunakan lebih dari sekali"
                )
            )

        question_numbers.add(item.question_number)

        if item.question_number <= 0:
            raise HTTPException(
                status_code=400,
                detail="Nomor soal harus lebih dari 0"
            )

        if item.points <= 0:
            raise HTTPException(
                status_code=400,
                detail="Point soal harus lebih dari 0"
            )

    start_utc = _to_naive_utc(getattr(data, "start_at", None))
    end_utc = _to_naive_utc(getattr(data, "end_at", None))
    if start_utc and end_utc and end_utc <= start_utc:
        raise HTTPException(
            status_code=400,
            detail="Waktu tutup tryout harus lebih akhir daripada waktu buka"
        )

    access_code = _normalize_access_code(getattr(data, "access_code", None))
    if access_code and len(access_code) > 32:
        raise HTTPException(
            status_code=400,
            detail="PIN/Token akses maksimal 32 karakter"
        )


# =========================================================
# GET SEMUA TRYOUT
# =========================================================

@router.get("")
def get_tryouts(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)
    )
):

    tryouts = (
        apply_org_filter(db.query(Tryout), Tryout, current_user)
        .order_by(Tryout.id.desc())
        .all()
    )

    # Satu query untuk nama semua pembuat tryout (bukan query per baris),
    # dipakai untuk kolom "Pembuat Soal" di tabel Paket Tryout.
    creator_ids = {tryout.created_by for tryout in tryouts}

    creator_names = {}
    if creator_ids:
        creators = (
            db.query(User.id, User.full_name, User.username)
            .filter(User.id.in_(creator_ids))
            .all()
        )
        creator_names = {
            c.id: (c.full_name or c.username)
            for c in creators
        }

    # Satu query GROUP BY untuk jumlah peserta (attempt) per tryout --
    # bukan query per baris. Dipakai frontend untuk menampilkan info
    # "sudah ada peserta" dan menonaktifkan tombol Hapus, karena
    # backend memang menolak hapus tryout yang sudah dikerjakan siswa
    # (lihat delete_tryout di bawah).
    participant_counts = dict(
        db.query(Attempt.tryout_id, func.count(Attempt.id))
        .group_by(Attempt.tryout_id)
        .all()
    )

    result = []

    for tryout in tryouts:

        questions = (
            db.query(TryoutQuestion)
            .filter(
                TryoutQuestion.tryout_id == tryout.id
            )
            .order_by(
                TryoutQuestion.question_number
            )
            .all()
        )

        result.append({
            "id": tryout.id,
            "title": tryout.title,
            "description": tryout.description,
            "subject_id": tryout.subject_id,
            "grade": tryout.grade,
            "duration_minutes": tryout.duration_minutes,
            "total_questions": tryout.total_questions,
            "max_score": tryout.max_score,
            "difficulty": tryout.difficulty,
            "created_by": tryout.created_by,
            "created_by_name": creator_names.get(tryout.created_by, "-"),
            "is_active": tryout.is_active,
            "start_at": _to_iso_utc(tryout.start_at),
            "end_at": _to_iso_utc(tryout.end_at),
            "has_access_code": bool(tryout.access_code),
            "access_code": None if current_user.role == Role.DEMO_VIEWER else tryout.access_code,
            "participant_count": participant_counts.get(tryout.id, 0),
            "questions": questions
        })

    return result


# =========================================================
# GET TRYOUT DETAIL
# =========================================================

@router.get("/{tryout_id}")
def get_tryout(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)
    )
):

    tryout = (
        db.query(Tryout)
        .filter(Tryout.id == tryout_id)
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan")

    questions = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == tryout.id
        )
        .order_by(
            TryoutQuestion.question_number
        )
        .all()
    )

    # -----------------------------------------------------
    # Snapshot soal (teks, tingkat kesulitan, dst) untuk form
    # Edit Tryout.
    #
    # Daftar bank soal di form sekarang di-paginasi dari server,
    # jadi soal yang SUDAH terpilih tidak bisa lagi dicari teksnya
    # dari "daftar soal yang sedang dimuat" seperti dulu. Karena
    # itu teksnya dibawa langsung di sini — 1 query untuk semua
    # soal (bukan per soal), dan tanpa kolom image_data.
    # -----------------------------------------------------

    question_ids = [item.question_id for item in questions]

    question_info = {}

    if question_ids:

        rows = (
            db.query(
                Question.id,
                Question.question_text,
                Question.stimulus_text,
                Question.image_position,
                Question.difficulty,
                Question.materi,
                Question.sub_materi,
                Question.kelas,
                Question.is_active,
                Question.image_data.is_not(None).label("has_image"),
            )
            .filter(Question.id.in_(question_ids))
            .all()
        )

        question_info = {row.id: row for row in rows}

    questions_payload = []

    for item in questions:

        info = question_info.get(item.question_id)

        questions_payload.append({
            "id": item.id,
            "tryout_id": item.tryout_id,
            "question_id": item.question_id,
            "question_number": item.question_number,
            "points": item.points,
            "question_text": (
                _shorten_text(info.question_text)
                if info else None
            ),
            "stimulus_text": info.stimulus_text if info else None,
            "image_position": (info.image_position or "AFTER_STIMULUS") if info else "AFTER_STIMULUS",
            "difficulty": info.difficulty if info else None,
            "materi": info.materi if info else None,
            "sub_materi": info.sub_materi if info else None,
            "kelas": info.kelas if info else None,
            "is_active": bool(info.is_active) if info else False,
            "has_image": bool(info.has_image) if info else False,
        })

    return {
        "id": tryout.id,
        "title": tryout.title,
        "description": tryout.description,
        "subject_id": tryout.subject_id,
        "grade": tryout.grade,
        "duration_minutes": tryout.duration_minutes,
        "total_questions": tryout.total_questions,
        "max_score": tryout.max_score,
        "difficulty": tryout.difficulty,
        "created_by": tryout.created_by,
        "is_active": tryout.is_active,
        "start_at": _to_iso_utc(tryout.start_at),
        "end_at": _to_iso_utc(tryout.end_at),
        "has_access_code": bool(tryout.access_code),
        "access_code": None if current_user.role == Role.DEMO_VIEWER else tryout.access_code,
        "questions": questions_payload
    }


# =========================================================
# GET REVIEW SOAL TRYOUT (untuk tombol "Review")
# =========================================================
# Menampilkan daftar soal & pilihan jawaban (tanpa pembahasan)
# dari sebuah paket tryout, dipakai untuk pratinjau seperti
# halaman cetak/PDF sebelum tryout dipakai siswa.

@router.get("/{tryout_id}/review")
def get_tryout_review(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)
    )
):

    tryout = (
        db.query(Tryout)
        .filter(Tryout.id == tryout_id)
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan")

    subject = (
        db.query(Subject)
        .filter(Subject.id == tryout.subject_id)
        .first()
    )

    tryout_questions = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == tryout.id
        )
        .order_by(
            TryoutQuestion.question_number
        )
        .all()
    )

    questions_payload = []

    for tryout_question in tryout_questions:

        question = (
            db.query(Question)
            .filter(Question.id == tryout_question.question_id)
            .first()
        )

        if not question:
            continue

        options = (
            db.query(QuestionOption)
            .filter(
                QuestionOption.question_id == question.id
            )
            .order_by(
                QuestionOption.option_code
            )
            .all()
        )

        questions_payload.append({
            "question_number": tryout_question.question_number,
            "question_id": question.id,
            "stimulus_text": question.stimulus_text,
            "question_text": question.question_text,
            "image_position": question.image_position or "AFTER_STIMULUS",
            "question_type": question.question_type,
            "true_label": getattr(question, "true_label", "Benar") or "Benar",
            "false_label": getattr(question, "false_label", "Salah") or "Salah",
            "points": tryout_question.points,
            "explanation": question.explanation,
            "has_image": question.has_image,
            "options": [
                {
                    "option_code": option.option_code,
                    "option_text": option.option_text,
                    "is_correct": option.is_correct,
                }
                for option in options
            ],
        })

    return {
        "id": tryout.id,
        "title": tryout.title,
        "description": tryout.description,
        "subject_name": subject.name if subject else "-",
        "grade": tryout.grade,
        "duration_minutes": tryout.duration_minutes,
        "total_questions": tryout.total_questions,
        "max_score": tryout.max_score,
        "difficulty": tryout.difficulty,
        "questions": questions_payload,
    }


# =========================================================
# GET SOAL YANG TERSEDIA (bank soal untuk form tryout)
# =========================================================
# ROUTE INI HARUS SEBELUM /{tryout_id}
#
# Dulu endpoint ini mengembalikan SEMUA soal aktif satu mata
# pelajaran lengkap dengan opsinya. Untuk bank ribuan soal itu
# berat: payload besar, kolom image_data (bytes gambar) ikut
# ter-load, dan browser merender ribuan baris sekaligus.
#
# Sekarang:
#   - dipaginasi di server (page & page_size, maks. 100/halaman)
#   - bisa dicari (search: isi soal atau ID soal)
#   - bisa dibatasi ke soal milik pengguna sendiri (scope=mine)
#   - kolom yang diambil hanya yang perlu untuk daftar; opsi
#     jawaban TIDAK ikut (dibuka per soal lewat GET
#     /api/questions/{id} saat baris di-expand), dan image_data
#     tidak pernah dibaca — has_image dihitung di database.
#
# scope:
#   "all"  -> semua soal aktif di mata pelajaran itu (ADMIN & GURU)
#   "mine" -> hanya soal yang dibuat pengguna yang sedang login

ALLOWED_BANK_SCOPES = ["all", "mine"]

BANK_PAGE_SIZE_MAX = 100

# Teks soal di daftar dipotong supaya payload tetap kecil (soal
# bacaan bisa sangat panjang). Teks lengkap diambil saat expand.
BANK_TEXT_PREVIEW_LENGTH = 300

RANDOM_PICK_MAX_PER_DIFFICULTY = 500


def _shorten_text(value, limit=BANK_TEXT_PREVIEW_LENGTH):

    if value is None:
        return ""

    if len(value) <= limit:
        return value

    return value[:limit].rstrip() + "…"


def _escape_like(value: str) -> str:

    return (
        value
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _validate_scope(scope: str):

    if scope not in ALLOWED_BANK_SCOPES:
        raise HTTPException(
            status_code=400,
            detail="Scope tidak valid"
        )


def _bank_filters(
    current_user,
    subject_id,
    scope,
    search,
    fase: str | None = None,
    kelas: str | None = None,
    materi: str | None = None,
):
    """Kumpulan kondisi WHERE bank soal (tanpa filter kesulitan)."""

    conditions = [
        Question.subject_id == subject_id,
        Question.is_active == True
    ]

    if not is_super_admin(current_user):
        conditions.append(Question.organization_id == get_user_org_id(current_user))

    if scope == "mine":
        conditions.append(
            Question.created_by == current_user.id
        )

    if fase:
        conditions.append(Question.fase == fase)

    if kelas:
        conditions.append(Question.kelas == kelas)

    if materi and materi.strip():
        conditions.append(
            Question.materi.ilike(
                f"%{_escape_like(materi.strip())}%",
                escape="\\",
            )
        )

    keyword = (search or "").strip()

    if keyword:
        like_kw = f"%{_escape_like(keyword)}%"
        text_condition = or_(
            Question.question_text.ilike(like_kw, escape="\\"),
            Question.materi.ilike(like_kw, escape="\\"),
            Question.sub_materi.ilike(like_kw, escape="\\"),
            Question.fase.ilike(like_kw, escape="\\"),
            Question.kelas.ilike(like_kw, escape="\\"),
        )

        # "#1048" atau "1048" -> cocokkan juga ID soal
        id_part = keyword.lstrip("#")

        if id_part.isdigit() and len(id_part) <= 9:
            conditions.append(
                or_(
                    text_condition,
                    Question.id == int(id_part)
                )
            )
        else:
            conditions.append(text_condition)

    return conditions


def _bank_query(db: Session):
    """Query kolom ringan untuk daftar bank soal.

    Sengaja select kolom (bukan entity Question) supaya kolom
    image_data (bytes gambar) tidak ikut terbaca dari database.
    """

    return (
        db.query(
            Question.id,
            Question.question_text,
            Question.question_type,
            Question.difficulty,
            Question.materi,
            Question.sub_materi,
            Question.fase,
            Question.kelas,
            Question.created_by,
            Question.image_data.is_not(None).label("has_image"),
            User.full_name.label("creator_full_name"),
            User.username.label("creator_username"),
        )
        .outerjoin(User, User.id == Question.created_by)
    )


def _bank_item(row, current_user):

    return {
        "id": row.id,
        "question_text": _shorten_text(row.question_text),
        "question_type": row.question_type,
        "difficulty": row.difficulty,
        "materi": row.materi,
        "sub_materi": row.sub_materi,
        "fase": row.fase,
        "kelas": row.kelas,
        "has_image": bool(row.has_image),
        "created_by": row.created_by,
        "created_by_name": (
            row.creator_full_name
            or row.creator_username
        ),
        "is_mine": (
            row.created_by is not None
            and row.created_by == current_user.id
        ),
    }


@router.get("/available/questions")
def get_available_questions(
    subject_id: int,
    difficulty: str | None = None,
    scope: str = "all",
    search: str | None = None,
    fase: str | None = None,
    kelas: str | None = None,
    materi: str | None = None,
    page: int = 1,
    page_size: int = 25,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    _validate_scope(scope)

    if difficulty and difficulty not in ALLOWED_DIFFICULTIES:
        raise HTTPException(
            status_code=400,
            detail="Difficulty tidak valid"
        )

    page_size = max(1, min(page_size, BANK_PAGE_SIZE_MAX))

    conditions = _bank_filters(
        current_user, subject_id, scope, search, fase, kelas, materi
    )

    # -----------------------------------------------------
    # Jumlah soal per tingkat kesulitan (untuk label chip
    # filter). Dihitung TANPA filter difficulty, tapi dengan
    # filter scope & search yang sedang aktif.
    # -----------------------------------------------------

    count_rows = (
        db.query(Question.difficulty, func.count(Question.id))
        .filter(*conditions)
        .group_by(Question.difficulty)
        .all()
    )

    difficulty_counts = {
        item: 0 for item in ALLOWED_DIFFICULTIES
    }

    for difficulty_value, count_value in count_rows:
        if difficulty_value in difficulty_counts:
            difficulty_counts[difficulty_value] = count_value

    type_count_rows = (
        db.query(Question.question_type, func.count(Question.id))
        .filter(*conditions)
        .group_by(Question.question_type)
        .all()
    )
    question_type_counts = {
        "MULTIPLE_CHOICE": 0,
        "MULTIPLE_RESPONSE": 0,
        "TRUE_FALSE": 0
    }
    for type_val, count_val in type_count_rows:
        if type_val in question_type_counts:
            question_type_counts[type_val] = count_val

    if difficulty:
        total = difficulty_counts[difficulty]
    else:
        total = sum(count_value for _, count_value in count_rows)

    total_pages = max(1, math.ceil(total / page_size))

    page = max(1, min(page, total_pages))

    list_conditions = list(conditions)

    if difficulty:
        list_conditions.append(
            Question.difficulty == difficulty
        )

    rows = (
        _bank_query(db)
        .filter(*list_conditions)
        .order_by(Question.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    meta_conditions = [
        Question.subject_id == subject_id,
        Question.is_active == True,
    ]
    if not is_super_admin(current_user):
        meta_conditions.append(Question.organization_id == get_user_org_id(current_user))
    if scope == "mine":
        meta_conditions.append(Question.created_by == current_user.id)

    available_kelas = sorted(
        {
            str(r[0]).strip()
            for r in db.query(Question.kelas)
            .filter(*meta_conditions, Question.kelas.isnot(None))
            .distinct()
            .all()
            if r[0] and str(r[0]).strip()
        }
    )
    available_materi = sorted(
        {
            str(r[0]).strip()
            for r in db.query(Question.materi)
            .filter(*meta_conditions, Question.materi.isnot(None))
            .distinct()
            .all()
            if r[0] and str(r[0]).strip()
        }
    )

    return {
        "items": [_bank_item(row, current_user) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "difficulty_counts": difficulty_counts,
        "question_type_counts": question_type_counts,
        "available_kelas": available_kelas,
        "available_materi": available_materi,
    }


# =========================================================
# PILIH SOAL ACAK (bank soal)
# =========================================================
# Mengambil sejumlah soal acak per tingkat kesulitan dari bank,
# memakai scope & pencarian yang sama dengan daftar di atas, dan
# melewati soal yang sudah dipilih (exclude_ids).

RANDOM_DIFFICULTY_PRESETS = {
    "balanced": {"EASY": 0.30, "MEDIUM": 0.50, "HARD": 0.20},
    "easy_focus": {"EASY": 0.50, "MEDIUM": 0.40, "HARD": 0.10},
    "hots_focus": {"EASY": 0.20, "MEDIUM": 0.40, "HARD": 0.40},
}


class RandomPickRequest(BaseModel):
    subject_id: int
    scope: str = "all"
    search: str | None = None
    kelas: str | None = None
    materi: str | None = None
    difficulty: str | None = None
    difficulty_preset: str | None = None
    exclude_ids: list[int] = Field(
        default_factory=list,
        max_length=5000
    )
    pg: int = Field(default=0, ge=0, le=RANDOM_PICK_MAX_PER_DIFFICULTY)
    pgk: int = Field(default=0, ge=0, le=RANDOM_PICK_MAX_PER_DIFFICULTY)
    bs: int = Field(default=0, ge=0, le=RANDOM_PICK_MAX_PER_DIFFICULTY)


def _sample_rows_with_preset(rows: list, wanted: int, preset_key: str | None) -> list:
    import random

    if len(rows) <= wanted:
        return rows

    ratios = RANDOM_DIFFICULTY_PRESETS.get(preset_key or "")
    if not ratios:
        return random.sample(rows, wanted)

    buckets = {"EASY": [], "MEDIUM": [], "HARD": [], "OTHER": []}
    for row in rows:
        diff = getattr(row, "difficulty", None)
        if diff in buckets:
            buckets[diff].append(row)
        else:
            buckets["OTHER"].append(row)

    selected = []
    selected_ids = set()

    quotas = {
        "EASY": int(round(wanted * ratios["EASY"])),
        "MEDIUM": int(round(wanted * ratios["MEDIUM"])),
    }
    quotas["HARD"] = max(0, wanted - quotas["EASY"] - quotas["MEDIUM"])

    for diff_key in ("EASY", "MEDIUM", "HARD"):
        pool = buckets[diff_key]
        take = min(len(pool), quotas[diff_key])
        if take > 0:
            chosen = random.sample(pool, take)
            selected.extend(chosen)
            selected_ids.update(r.id for r in chosen)

    shortfall = wanted - len(selected)
    if shortfall > 0:
        remaining_pool = [r for r in rows if r.id not in selected_ids]
        if remaining_pool:
            selected.extend(random.sample(remaining_pool, min(len(remaining_pool), shortfall)))

    return selected


@router.post("/available/questions/random")
def pick_random_questions(
    data: RandomPickRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    _validate_scope(data.scope)

    if data.difficulty and data.difficulty not in ALLOWED_DIFFICULTIES:
        raise HTTPException(
            status_code=400,
            detail="Difficulty tidak valid"
        )

    conditions = _bank_filters(
        current_user,
        data.subject_id,
        data.scope,
        data.search,
        kelas=data.kelas,
        materi=data.materi,
    )

    if data.difficulty:
        conditions.append(Question.difficulty == data.difficulty)

    if data.exclude_ids:
        conditions.append(~Question.id.in_(data.exclude_ids))

    requested = {
        "MULTIPLE_CHOICE": data.pg,
        "MULTIPLE_RESPONSE": data.pgk,
        "TRUE_FALSE": data.bs,
    }

    items = []
    picked = {}

    for q_type, wanted in requested.items():

        picked[q_type] = 0

        if wanted <= 0:
            continue

        query = (
            _bank_query(db)
            .filter(
                *conditions,
                Question.question_type == q_type
            )
        )

        rows = query.all()
        rows = _sample_rows_with_preset(
            rows,
            wanted,
            None if data.difficulty else data.difficulty_preset,
        )

        picked[q_type] = len(rows)

        items.extend(
            _bank_item(row, current_user) for row in rows
        )

    return {
        "items": items,
        "requested": requested,
        "picked": picked,
    }


# =========================================================
# CREATE TRYOUT
# =========================================================

@router.post("")
def create_tryout(
    data: TryoutCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    validate_tryout_data(data)

    # -----------------------------------------------------
    # Cek subject
    # -----------------------------------------------------

    subject = (
        db.query(Subject)
        .filter(Subject.id == data.subject_id)
        .first()
    )

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Mata pelajaran tidak ditemukan"
        )

    if not subject.is_active:
        raise HTTPException(
            status_code=400,
            detail="Mata pelajaran tidak aktif"
        )

    # -----------------------------------------------------
    # Cek soal
    # -----------------------------------------------------

    question_ids = [
        item.question_id
        for item in data.questions
    ]

    if question_ids:

        questions = (
            apply_org_filter(db.query(Question), Question, current_user)
            .filter(
                Question.id.in_(question_ids),
                Question.is_active == True
            )
            .all()
        )

        if len(questions) != len(question_ids):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ada soal yang tidak ditemukan "
                    "atau tidak aktif"
                )
            )

        invalid_questions = [
            q.id
            for q in questions
            if q.subject_id != data.subject_id
        ]

        if invalid_questions:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Ada soal yang tidak sesuai "
                    "dengan mata pelajaran tryout: "
                    + str(invalid_questions)
                )
            )

    # -----------------------------------------------------
    # Buat TRYOUT
    # -----------------------------------------------------

    tryout = Tryout(
        title=data.title.strip(),
        description=data.description,
        subject_id=data.subject_id,
        grade=data.grade,
        duration_minutes=data.duration_minutes,
        total_questions=len(data.questions),
        max_score=data.max_score,
        difficulty=(data.difficulty.strip() if data.difficulty else None),
        created_by=current_user.id,
        is_active=data.is_active,
        start_at=_to_naive_utc(data.start_at),
        end_at=_to_naive_utc(data.end_at),
        access_code=_normalize_access_code(data.access_code),
        organization_id=resolve_write_org_id(current_user),
        visibility="ORG",
    )

    db.add(tryout)
    db.flush()

    # -----------------------------------------------------
    # Tambahkan soal
    # -----------------------------------------------------

    for item in data.questions:

        tryout_question = TryoutQuestion(
            tryout_id=tryout.id,
            question_id=item.question_id,
            question_number=item.question_number,
            points=item.points
        )

        db.add(tryout_question)

    db.flush()
    record_audit_log(
        db,
        current_user,
        "TRYOUT_CREATE",
        "tryout",
        tryout.id,
        f"Membuat tryout '{tryout.title}' ({len(data.questions)} soal)",
    )
    db.commit()
    db.refresh(tryout)

    return {
        "success": True,
        "message": "Tryout berhasil dibuat",
        "id": tryout.id
    }


# =========================================================
# UPDATE TRYOUT
# =========================================================

@router.put("/{tryout_id}")
def update_tryout(
    tryout_id: int,
    data: TryoutUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    validate_tryout_data(data)

    tryout = (
        db.query(Tryout)
        .filter(Tryout.id == tryout_id)
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, tryout)
    if not can_manage_content(current_user, tryout):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin mengubah tryout ini")

    # -----------------------------------------------------
    # Cek subject
    # -----------------------------------------------------

    subject = (
        db.query(Subject)
        .filter(Subject.id == data.subject_id)
        .first()
    )

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Mata pelajaran tidak ditemukan"
        )

    if not subject.is_active:
        raise HTTPException(
            status_code=400,
            detail="Mata pelajaran tidak aktif"
        )

    # -----------------------------------------------------
    # Cek soal
    # -----------------------------------------------------

    question_ids = [
        item.question_id
        for item in data.questions
    ]

    if question_ids:

        questions = (
            apply_org_filter(db.query(Question), Question, current_user)
            .filter(
                Question.id.in_(question_ids),
                Question.is_active == True
            )
            .all()
        )

        if len(questions) != len(question_ids):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ada soal yang tidak ditemukan "
                    "atau tidak aktif"
                )
            )

        invalid_questions = [
            q.id
            for q in questions
            if q.subject_id != data.subject_id
        ]

        if invalid_questions:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Ada soal yang tidak sesuai "
                    "dengan mata pelajaran tryout: "
                    + str(invalid_questions)
                )
            )

    # -----------------------------------------------------
    # Update data TRYOUT
    # -----------------------------------------------------

    tryout.title = data.title.strip()
    tryout.description = data.description
    tryout.subject_id = data.subject_id
    tryout.grade = data.grade
    tryout.duration_minutes = data.duration_minutes
    tryout.total_questions = len(data.questions)
    tryout.max_score = data.max_score
    tryout.difficulty = data.difficulty.strip() if data.difficulty else None
    tryout.is_active = data.is_active
    tryout.start_at = _to_naive_utc(data.start_at)
    tryout.end_at = _to_naive_utc(data.end_at)
    tryout.access_code = _normalize_access_code(data.access_code)

    # -----------------------------------------------------
    # Hapus soal lama
    # -----------------------------------------------------

    db.query(TryoutQuestion).filter(
        TryoutQuestion.tryout_id == tryout.id
    ).delete(
        synchronize_session=False
    )

    # -----------------------------------------------------
    # Masukkan soal baru
    # -----------------------------------------------------

    for item in data.questions:

        db.add(
            TryoutQuestion(
                tryout_id=tryout.id,
                question_id=item.question_id,
                question_number=item.question_number,
                points=item.points
            )
        )

    record_audit_log(
        db,
        current_user,
        "TRYOUT_UPDATE",
        "tryout",
        tryout.id,
        f"Memperbarui tryout '{tryout.title}' ({len(data.questions)} soal)",
    )
    db.commit()

    return {
        "success": True,
        "message": "Tryout berhasil diperbarui"
    }


# =========================================================
# DELETE TRYOUT
# =========================================================

@router.delete("/{tryout_id}")
def delete_tryout(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN)
    )
):

    tryout = (
        db.query(Tryout)
        .filter(Tryout.id == tryout_id)
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, tryout)
    if not can_manage_content(current_user, tryout):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin menghapus tryout ini")

    # -----------------------------------------------------
    # Jangan hapus tryout yang sudah dikerjakan siswa
    # -----------------------------------------------------

    attempt = (
        db.query(Attempt)
        .filter(
            Attempt.tryout_id == tryout.id
        )
        .first()
    )

    if attempt:
        # Proteksi Riwayat Ujian: Arsipkan (nonaktifkan) tryout alih-alih hard delete
        # agar seluruh riwayat attempt, jawaban, dan analitik nilai siswa tetap aman
        tryout.is_active = False
        db.commit()
        return {
            "success": True,
            "message": (
                f'Tryout "{tryout.title}" berhasil diarsipkan (dinonaktifkan) '
                "karena sudah memiliki riwayat pengerjaan siswa. Riwayat nilai siswa tetap aman."
            ),
        }

    # -----------------------------------------------------
    # Hapus relasi soal
    # -----------------------------------------------------

    db.query(TryoutQuestion).filter(
        TryoutQuestion.tryout_id == tryout.id
    ).delete(
        synchronize_session=False
    )

    # -----------------------------------------------------
    # Hapus tryout
    # -----------------------------------------------------

    tryout_title = tryout.title
    tryout_id_val = tryout.id
    db.delete(tryout)
    record_audit_log(
        db,
        current_user,
        "TRYOUT_DELETE",
        "tryout",
        tryout_id_val,
        f"Menghapus tryout '{tryout_title}'",
    )
    db.commit()

    return {
        "success": True,
        "message": "Tryout berhasil dihapus"
    }


# =========================================================
# GET LEADERBOARD
# =========================================================

@router.get("/{tryout_id}/leaderboard")
def get_tryout_leaderboard(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU, Role.SISWA, Role.DEMO_VIEWER))
):
    tryout = db.query(Tryout).filter(Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan"
        )
    if getattr(tryout, "visibility", "ORG") != "PUBLIC":
        ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan")
        
    # Get all submitted attempts with results and student info
    attempts_data = (
        db.query(Attempt, Result, Student)
        .join(Result, Result.attempt_id == Attempt.id)
        .join(Student, Student.id == Attempt.student_id)
        .filter(Attempt.tryout_id == tryout_id)
        .filter(Attempt.status == "SUBMITTED")
        .all()
    )
    
    attempts_list = [row[0] for row in attempts_data]
    attempt_numbers = compute_attempt_numbers(attempts_list)
    opt_out_user_ids = {
        uid
        for (uid,) in db.query(User.id)
        .filter(
            User.id.in_([s.user_id for _, _, s in attempts_data]),
            User.leaderboard_opt_out.is_(True),
        )
        .all()
    } if attempts_data else set()
    
    leaderboard_data = []
    for attempt, result, student in attempts_data:
        # Calculate duration in seconds
        duration = 0
        if attempt.started_at and attempt.finished_at:
            duration = int((attempt.finished_at - attempt.started_at).total_seconds())
            
        attempt_number, attempt_total = attempt_numbers.get(attempt.id, (1, 1))
        is_opted_out = student.user_id in opt_out_user_ids and (
            current_user.role == Role.SISWA
            or getattr(tryout, "visibility", "ORG") == "PUBLIC"
        )
            
        leaderboard_data.append({
            "student_id": None if is_opted_out else student.id,
            "user_id": None if is_opted_out else student.user_id,
            "student_name": "Peserta (Disamarkan)" if is_opted_out else student.full_name,
            "started_at": attempt.started_at,
            "finished_at": attempt.finished_at,
            "duration_seconds": duration,
            "score": result.score,
            "attempt_number": attempt_number,
            "attempt_total": attempt_total,
        })
        
    # Sort by score DESC, then duration ASC
    leaderboard_data.sort(key=lambda x: (-x["score"], x["duration_seconds"]))
    
    # Assign ranks
    for i, data in enumerate(leaderboard_data):
        data["rank"] = i + 1
        
    return {
        "tryout_id": tryout_id,
        "leaderboard": leaderboard_data
    }


# =========================================================
# ITEM ANALYSIS
# =========================================================

@router.get("/{tryout_id}/item-analysis", response_model=schemas.ItemAnalysisResponse)
def get_item_analysis(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Mengambil data analisis butir soal (item analysis) untuk tryout tertentu.
    Hanya bisa diakses oleh ADMIN dan GURU.
    """
    if current_user.role not in [Role.ADMIN, Role.GURU, Role.DEMO_VIEWER]:
        raise HTTPException(status_code=403, detail="Akses ditolak")

    tryout = db.query(models.Tryout).filter(models.Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(status_code=404, detail="Tryout tidak ditemukan")
    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan")

    # Get all finished attempts
    attempts = db.query(models.Attempt).filter(
        models.Attempt.tryout_id == tryout_id,
        models.Attempt.finished_at != None,
        models.Attempt.score != None
    ).all()
    
    total_attempts = len(attempts)
    attempt_ids = [a.id for a in attempts]
    
    # Get all questions in the tryout
    tryout_questions = (
        db.query(models.TryoutQuestion, models.Question)
        .join(models.Question, models.TryoutQuestion.question_id == models.Question.id)
        .filter(models.TryoutQuestion.tryout_id == tryout_id)
        .order_by(models.TryoutQuestion.question_number)
        .all()
    )
    
    # Get all answers for these attempts
    all_answers = []
    if attempt_ids:
        all_answers = db.query(models.Answer).filter(
            models.Answer.attempt_id.in_(attempt_ids)
        ).all()
        
    # Build dictionary of answers: question_id -> list of AttemptAnswer
    answers_by_question = {}
    for answer in all_answers:
        if answer.question_id not in answers_by_question:
            answers_by_question[answer.question_id] = []
        answers_by_question[answer.question_id].append(answer)
        
    questions_stats = []
    
    for tq, q in tryout_questions:
        q_answers = answers_by_question.get(q.id, [])
        total_answered = len(q_answers)
        correct_count = sum(1 for a in q_answers if a.is_correct)
        blank_count = sum(1 for a in q_answers if not a.selected_option)
        wrong_count = total_answered - correct_count - blank_count
        
        difficulty_index = (correct_count / total_answered) if total_answered > 0 else 0
        
        # Count options
        option_counts = {}
        for a in q_answers:
            if a.selected_option:
                option_counts[a.selected_option] = option_counts.get(a.selected_option, 0) + 1
                
        # Format options_distribution
        q_options = db.query(models.QuestionOption).filter(models.QuestionOption.question_id == q.id).order_by(models.QuestionOption.option_code).all()
        options_distribution = []
        for opt in q_options:
            options_distribution.append({
                "option_code": opt.option_code,
                "option_text": opt.option_text,
                "is_correct": opt.is_correct,
                "count": option_counts.get(opt.option_code, 0)
            })
            
        questions_stats.append({
            "question_number": tq.question_number,
            "question_id": q.id,
            "question_text": q.question_text,
            "total_answered": total_answered,
            "correct_count": correct_count,
            "wrong_count": wrong_count,
            "blank_count": blank_count,
            "difficulty_index": round(difficulty_index, 2),
            "options_distribution": options_distribution
        })
        
    return {
        "tryout_id": tryout.id,
        "tryout_title": tryout.title,
        "total_attempts": total_attempts,
        "questions": questions_stats
    }


# =========================================================
# LIVE MONITOR UJIAN
# =========================================================

@router.get("/{tryout_id}/live-monitor")
def get_tryout_live_monitor(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)),
):
    tryout = db.query(Tryout).filter(Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(status_code=404, detail="Tryout tidak ditemukan")
    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan")

    total_questions = (
        db.query(func.count(TryoutQuestion.id))
        .filter(TryoutQuestion.tryout_id == tryout_id)
        .scalar()
        or 0
    )

    attempts_rows = (
        db.query(Attempt, Student, Result.score)
        .join(Student, Student.id == Attempt.student_id)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .filter(Attempt.tryout_id == tryout_id)
        .all()
    )

    answer_counts = dict(
        db.query(Answer.attempt_id, func.count(Answer.id))
        .join(Attempt, Attempt.id == Answer.attempt_id)
        .filter(
            Attempt.tryout_id == tryout_id,
            Answer.selected_option.isnot(None),
            Answer.selected_option != "",
        )
        .group_by(Answer.attempt_id)
        .all()
    )

    now_utc = datetime.now(timezone.utc)
    duration_seconds = max(0, int((tryout.duration_minutes or 0) * 60))
    is_demo = current_user.role == Role.DEMO_VIEWER

    in_progress_count = 0
    submitted_count = 0
    participants = []

    for index, (attempt, student, result_score) in enumerate(attempts_rows, start=1):
        status = attempt.status or "IN_PROGRESS"
        if status == "SUBMITTED":
            submitted_count += 1
        else:
            in_progress_count += 1

        remaining_seconds = None
        if status != "SUBMITTED" and attempt.started_at:
            started_utc = (
                attempt.started_at.replace(tzinfo=timezone.utc)
                if attempt.started_at.tzinfo is None
                else attempt.started_at.astimezone(timezone.utc)
            )
            elapsed = int((now_utc - started_utc).total_seconds())
            remaining_seconds = max(0, duration_seconds - max(0, elapsed))

        participants.append({
            "attempt_id": attempt.id,
            "student_id": student.id,
            "student_name": f"Peserta Demo #{index}" if is_demo else student.full_name,
            "status": status,
            "answered_count": int(answer_counts.get(attempt.id, 0)),
            "total_questions": int(total_questions),
            "tab_switches_count": int(attempt.tab_switches_count or 0),
            "started_at": attempt.started_at,
            "finished_at": attempt.finished_at,
            "remaining_seconds": remaining_seconds,
            "score": result_score if result_score is not None else attempt.score,
        })

    participants.sort(
        key=lambda row: (
            0 if row["status"] != "SUBMITTED" else 1,
            -row["tab_switches_count"],
            -(row["started_at"].timestamp() if row["started_at"] else 0),
        )
    )

    return {
        "tryout_id": tryout.id,
        "tryout_title": tryout.title,
        "is_active": bool(tryout.is_active),
        "duration_minutes": int(tryout.duration_minutes or 0),
        "total_questions": int(total_questions),
        "in_progress_count": in_progress_count,
        "submitted_count": submitted_count,
        "total_attempts": len(participants),
        "checked_at": now_utc.isoformat(),
        "participants": participants,
    }
