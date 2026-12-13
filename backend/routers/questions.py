import logging
import random
import re

import ai_providers
import curriculum_catalog
import document_parser
import image_service
from ai_quota import enforce_ai_daily_quota
from audit_log import record_audit_log
from database import get_db
from dependencies import require_role
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from models import (
    Answer,
    Practice,
    PracticeAnswer,
    PracticeAttempt,
    PracticeQuestion,
    Question,
    QuestionOption,
    StudentQuestionBookmark,
    Subject,
    Tryout,
    TryoutQuestion,
    User,
)
from question_codes import (
    ensure_unique_question_code,
    generate_next_question_code,
    normalize_question_code,
)
from roles import Role
from tenant_scope import (
    apply_org_filter,
    can_manage_content,
    ensure_same_org_or_super_admin,
    get_user_org_id,
    is_super_admin,
    resolve_write_org_id,
)
from schemas import (
    AIChunkProcessRequest,
    AIChunkProcessResponse,
    AIDocumentChunk,
    AIDocumentPrepareResponse,
    AIExplanationRequest,
    AIExplanationResponse,
    AIExtractedQuestion,
    AIPromptPreviewResponse,
    AIQuestionGenerateRequest,
    AIQuestionGenerateResponse,
    AIVerifyAnswerRequest,
    AIVerifyAnswerResponse,
    AutoTagBatchRequest,
    AutoTagBatchResponse,
    AutoTagQuestionResponse,
    DifficultyCalibrationApplyRequest,
    DifficultyCalibrationApplyResponse,
    DifficultyCalibrationItem,
    DifficultyCalibrationResponse,
    DifficultyReclassifyBatchRequest,
    DifficultyReclassifyBatchResponse,
    DifficultyReclassifyItem,
    QuestionCoverageResponse,
    TopicCoverageItem,
    QuestionCreate,
    QuestionListResponse,
    QuestionResponse,
    QuestionUpdate,
)
from sqlalchemy import case, func
from sqlalchemy.orm import Session, defer

router = APIRouter(
    prefix="/api/questions",
    tags=["Questions"]
)

logger = logging.getLogger(__name__)


def _has_student_attempts_for_question(db: Session, question_id: int) -> bool:
    has_practice_attempt = (
        db.query(PracticeAttempt.id)
        .join(
            PracticeQuestion,
            PracticeQuestion.practice_id == PracticeAttempt.practice_id,
        )
        .filter(PracticeQuestion.question_id == question_id)
        .first()
    )
    if has_practice_attempt:
        return True

    has_tryout_answer = (
        db.query(Answer.id)
        .filter(Answer.question_id == question_id)
        .first()
    )
    return bool(has_tryout_answer)


def _ensure_safe_question_edit(
    db: Session,
    question: Question,
    question_data: QuestionUpdate,
) -> None:
    if not _has_student_attempts_for_question(db, question.id):
        return

    if question.question_type != question_data.question_type:
        raise HTTPException(
            status_code=409,
            detail=(
                "Tipe soal tidak dapat diubah karena soal ini sudah pernah dikerjakan siswa. "
                "Anda tetap dapat mengedit teks soal, pengantar, gambar, pembahasan, dan metadata."
            ),
        )

    existing_options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == question.id)
        .all()
    )
    existing_map = {
        opt.option_code.strip().upper(): bool(opt.is_correct)
        for opt in existing_options
    }
    incoming_map = {
        opt.option_code.strip().upper(): bool(opt.is_correct)
        for opt in question_data.options
    }

    if set(existing_map.keys()) != set(incoming_map.keys()) or existing_map != incoming_map:
        raise HTTPException(
            status_code=409,
            detail=(
                "Kunci jawaban dan jumlah/kode opsi tidak dapat diubah karena soal ini sudah pernah "
                "dikerjakan siswa. Anda tetap dapat mengedit teks soal, pengantar, gambar, pembahasan, dan metadata."
            ),
        )


ALLOWED_TYPES = [
    "MULTIPLE_CHOICE",
    "TRUE_FALSE",
    "MULTIPLE_RESPONSE",
]

ALLOWED_DIFFICULTIES = [
    "EASY",
    "MEDIUM",
    "HARD"
]

ALLOWED_SOURCES = [
    "MANUAL",
    "AI_GENERATED",
    "IMPORT_DOCUMENT",
    "IMPORT_IMAGE",
]

ALLOWED_OPTIONS = [
    "A",
    "B",
    "C",
    "D"
]

ALLOWED_OPTIONS_MCMA = [
    "1",
    "2",
    "3",
    "4"
]

def get_allowed_options(question_type: str) -> list[str]:
    if question_type == "MULTIPLE_RESPONSE":
        return ALLOWED_OPTIONS_MCMA
    elif question_type == "TRUE_FALSE":
        return ["1", "2", "3", "4", "5"]
    return ALLOWED_OPTIONS



# =========================================================
# VALIDATE QUESTION
# =========================================================

def validate_question_data(question_data):

    if question_data.question_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Tipe soal tidak valid"
        )

    if question_data.difficulty not in ALLOWED_DIFFICULTIES:
        raise HTTPException(
            status_code=400,
            detail="Tingkat kesulitan tidak valid"
        )

    if not question_data.question_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Pertanyaan wajib diisi"
        )

    if question_data.points <= 0:
        raise HTTPException(
            status_code=400,
            detail="Bobot soal harus lebih besar dari 0"
        )

    if question_data.question_type == "MULTIPLE_CHOICE":
        allowed = get_allowed_options(question_data.question_type)
        if len(question_data.options) != len(allowed):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Soal pilihan ganda harus memiliki "
                    f"{len(allowed)} pilihan"
                )
            )

        option_codes = []
        correct_count = 0

        for option in question_data.options:
            code = option.option_code.strip().upper()

            if code not in allowed:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pilihan {code} tidak valid"
                )

            if code in option_codes:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pilihan {code} duplikat"
                )

            if not option.option_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Teks pilihan {code} wajib diisi"
                )

            option_codes.append(code)

            if option.is_correct:
                correct_count += 1

        if set(option_codes) != set(allowed):
            raise HTTPException(
                status_code=400,
                detail="Pilihan harus terdiri dari A, B, C, dan D"
            )

        if correct_count != 1:
            raise HTTPException(
                status_code=400,
                detail="Harus ada tepat satu jawaban benar"
            )

    elif question_data.question_type == "MULTIPLE_RESPONSE":
        allowed = get_allowed_options(question_data.question_type)
        if len(question_data.options) != len(allowed):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Soal pilihan ganda kompleks harus memiliki "
                    f"{len(allowed)} pilihan"
                )
            )

        option_codes = []
        correct_count = 0

        for option in question_data.options:
            code = option.option_code.strip().upper()

            if code not in allowed:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pilihan {code} tidak valid"
                )

            if code in option_codes:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pilihan {code} duplikat"
                )

            if not option.option_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Teks pilihan {code} wajib diisi"
                )

            option_codes.append(code)

            if option.is_correct:
                correct_count += 1

        if set(option_codes) != set(allowed):
            raise HTTPException(
                status_code=400,
                detail="Pilihan harus terdiri dari A, B, C, dan D"
            )

        if correct_count < 1:
            raise HTTPException(
                status_code=400,
                detail="Harus ada minimal satu jawaban benar"
            )

    elif question_data.question_type == "TRUE_FALSE":
        if len(question_data.options) < 2 or len(question_data.options) > 5:
            raise HTTPException(
                status_code=400,
                detail="Soal benar-salah majemuk harus memiliki 2 hingga 5 pernyataan"
            )

        option_codes = []
        for option in question_data.options:
            code = option.option_code.strip().upper()

            if not code:
                raise HTTPException(
                    status_code=400,
                    detail="Kode pernyataan wajib diisi"
                )

            if code in option_codes:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pernyataan {code} duplikat"
                )

            if not option.option_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Teks pernyataan {code} wajib diisi"
                )

            option_codes.append(code)


# =========================================================
# CEK PEMAKAIAN SOAL DI TRYOUT
#
# Dipakai sebelum menghapus atau menonaktifkan soal, supaya
# soal yang sudah dipasang di sebuah tryout tidak bisa hilang
# begitu saja. Kalau ini dibiarkan, siswa yang mengerjakan
# tryout akan melihat soal lebih sedikit dari total_questions
# aslinya (soal nonaktif/terhapus di-skip di endpoint siswa),
# padahal saat penilaian soal itu tetap dihitung sebagai salah
# — hasilnya nilai siswa jadi tidak akurat.
# =========================================================

def get_tryout_titles_using_question(
    db: Session,
    question_id: int
) -> list[str]:

    rows = (
        db.query(Tryout.title)
        .join(
            TryoutQuestion,
            TryoutQuestion.tryout_id == Tryout.id
        )
        .filter(
            TryoutQuestion.question_id == question_id
        )
        .distinct()
        .all()
    )

    return [row[0] for row in rows]


# =========================================================
from bs4 import BeautifulSoup

def clean_html(raw_html):
    if not raw_html: return ""
    return BeautifulSoup(raw_html, "html.parser").get_text().strip()

@router.get("/find-duplicates", response_model=list)
def find_duplicates(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    """
    Mencari soal-soal duplikat di database berdasarkan kemiripan teks.
    """
    questions = (
        apply_org_filter(db.query(Question), Question, current_user)
        .filter(Question.is_active.is_(True))
        .all()
    )
    question_ids = [q.id for q in questions]
    all_options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id.in_(question_ids))
        .all()
        if question_ids
        else []
    )
    
    options_by_q = {}
    for opt in all_options:
        options_by_q.setdefault(opt.question_id, []).append(opt.option_text)
    
    # Pre-clean text to speed up processing
    cleaned_combined = {}
    cleaned_display = {}
    for q in questions:
        base_display = clean_html(q.question_text)
        cleaned_display[q.id] = base_display
        
        ops = options_by_q.get(q.id, [])
        opts_text = " ".join([clean_html(o) for o in ops])
        combined_text = f"{base_display} {opts_text}".strip()
        cleaned_combined[q.id] = combined_text

    duplicates_groups = []
    processed_ids = set()

    for i in range(len(questions)):
        q1 = questions[i]
        if q1.id in processed_ids:
            continue
            
        group = []
        text1_combined = cleaned_combined[q1.id]
        if not text1_combined:
            continue

        for j in range(i + 1, len(questions)):
            q2 = questions[j]
            if q2.id in processed_ids:
                continue
                
            text2_combined = cleaned_combined[q2.id]
            if not text2_combined:
                continue

            # Calculate ratio
            ratio = difflib.SequenceMatcher(None, text1_combined.lower(), text2_combined.lower()).ratio()
            if ratio > 0.85:
                if not group:
                    group.append({"id": q1.id, "text": cleaned_display[q1.id], "subject": None, "created_at": None})
                    processed_ids.add(q1.id)
                group.append({"id": q2.id, "text": cleaned_display[q2.id], "subject": None, "created_at": None})
                processed_ids.add(q2.id)
                
        if group:
            duplicates_groups.append(group)

    return duplicates_groups

from pydantic import BaseModel
class BulkDeleteRequest(BaseModel):
    question_ids: list[int | str]

@router.post("/bulk-delete")
def bulk_delete_questions(
    request: BulkDeleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    """
    Menghapus banyak soal sekaligus dengan proteksi riwayat jawaban siswa.
    - Soal tanpa riwayat jawaban & tidak dipakai tryout aktif / latihan terbit
      (termasuk soal duplikat pada paket draf/nonaktif) akan dihapus permanen.
    - Soal yang sudah memiliki riwayat jawaban atau dipakai tryout aktif akan
      diarsipkan (is_active=False).
    """
    deleted_count = 0
    archived_count = 0
    skipped_practice_count = 0

    for qid in request.question_ids:
        try:
            qid_int = int(qid)
        except (ValueError, TypeError):
            continue

        q = (
            apply_org_filter(db.query(Question), Question, current_user)
            .filter(Question.id == qid_int)
            .with_for_update()
            .first()
        )
        if not q or not can_manage_content(current_user, q):
            continue

        # Hak akses: Guru hanya dapat menghapus soal miliknya sendiri
        if current_user.role == Role.GURU and q.created_by != current_user.id:
            continue

        has_answers = db.query(Answer.id).filter(Answer.question_id == q.id).first() is not None
        has_practice_answers = (
            db.query(PracticeAnswer.id)
            .filter(PracticeAnswer.question_id == q.id)
            .first()
            is not None
        )
        is_in_active_tryout = (
            db.query(TryoutQuestion.id)
            .join(Tryout, Tryout.id == TryoutQuestion.tryout_id)
            .filter(
                TryoutQuestion.question_id == q.id,
                Tryout.is_active.is_(True),
            )
            .first()
            is not None
        )
        is_in_published_practice = (
            db.query(PracticeQuestion.id)
            .join(Practice, Practice.id == PracticeQuestion.practice_id)
            .filter(
                PracticeQuestion.question_id == q.id,
                Practice.status == "PUBLISHED",
            )
            .first()
            is not None
        )

        if is_in_published_practice:
            skipped_practice_count += 1
            continue

        if has_answers or has_practice_answers or is_in_active_tryout:
            # Proteksi Riwayat: Jangan hapus permanen agar tidak merusak data ujian aktif / nilai
            q.is_active = False
            archived_count += 1
        else:
            # Aman dihapus permanen: lepaskan dulu dari paket draf/nonaktif bila ada
            affected_tryout_ids = [
                row[0]
                for row in db.query(TryoutQuestion.tryout_id)
                .filter(TryoutQuestion.question_id == q.id)
                .all()
            ]
            db.query(TryoutQuestion).filter(TryoutQuestion.question_id == q.id).delete(
                synchronize_session=False
            )
            db.query(PracticeQuestion).filter(PracticeQuestion.question_id == q.id).delete(
                synchronize_session=False
            )
            db.query(StudentQuestionBookmark).filter(StudentQuestionBookmark.question_id == q.id).delete(
                synchronize_session=False
            )
            db.query(QuestionOption).filter(QuestionOption.question_id == q.id).delete(
                synchronize_session=False
            )
            db.delete(q)
            db.flush()
            for tid in set(affected_tryout_ids):
                tryout_obj = db.query(Tryout).filter(Tryout.id == tid).first()
                if tryout_obj:
                    tryout_obj.total_questions = (
                        db.query(TryoutQuestion)
                        .filter(TryoutQuestion.tryout_id == tid)
                        .count()
                    )
            deleted_count += 1

    db.commit()

    msg_parts = []
    if deleted_count > 0:
        msg_parts.append(f"{deleted_count} soal berhasil dihapus")
    if archived_count > 0:
        msg_parts.append(f"{archived_count} soal dinonaktifkan/diarsipkan demi integritas data riwayat nilai")
    if skipped_practice_count > 0:
        msg_parts.append(
            f"{skipped_practice_count} soal tidak diproses karena masih dipakai latihan terbit"
        )

    if msg_parts:
        record_audit_log(
            db,
            current_user,
            "QUESTION_BULK_DELETE",
            "question",
            None,
            f"Hapus massal soal: {', '.join(msg_parts)}",
        )
        db.commit()

    return {"message": ", ".join(msg_parts) or "Tidak ada soal yang diproses."}



# GET QUESTIONS
# =========================================================

@router.get("", response_model=QuestionListResponse)
def get_questions(
    page: int = 1,
    limit: int = 10,
    search: str | None = None,
    subject_id: int | None = None,
    question_type: str | None = None,
    difficulty: str | None = None,
    fase: str | None = None,
    kelas: str | None = None,
    materi: str | None = None,
    is_active: bool | None = None,
    explanation_status: str | None = None,
    has_image: bool | None = None,
    source: str | None = None,
    only_mine: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)
    )
):
    query = apply_org_filter(
        db.query(Question).options(defer(Question.image_data)),
        Question,
        current_user,
    )

    if search:
        search_kw = f"%{search}%"
        query = query.outerjoin(Subject, Question.subject_id == Subject.id).filter(
            (Question.question_text.ilike(search_kw))
            | (Question.question_code.ilike(search_kw))
            | (Subject.name.ilike(search_kw))
            | (Question.materi.ilike(search_kw))
            | (Question.sub_materi.ilike(search_kw))
            | (Question.fase.ilike(search_kw))
            | (Question.kelas.ilike(search_kw))
        )

    if subject_id is not None:
        query = query.filter(Question.subject_id == subject_id)

    if question_type:
        query = query.filter(Question.question_type == question_type)

    if difficulty:
        query = query.filter(Question.difficulty == difficulty)

    if fase:
        query = query.filter(Question.fase == fase)

    if kelas:
        query = query.filter(Question.kelas == kelas)

    if materi and materi.strip():
        query = query.filter(Question.materi.ilike(f"%{materi.strip()}%"))

    if is_active is not None:
        query = query.filter(Question.is_active == is_active)

    if explanation_status:
        if explanation_status == "COMPLETE":
            query = query.filter(Question.explanation != None, Question.explanation != "")
        elif explanation_status == "INCOMPLETE":
            query = query.filter((Question.explanation == None) | (Question.explanation == ""))

    if has_image is True:
        query = query.filter(Question.image_data.is_not(None))
    elif has_image is False:
        query = query.filter(Question.image_data.is_(None))

    if source and source.strip():
        query = query.filter(Question.source == source.strip().upper())

    if only_mine:
        query = query.filter(Question.created_by == current_user.id)

    total = query.count()

    rows = (
        query
        .add_columns(Question.image_data.is_not(None).label("has_image_flag"))
        .order_by(Question.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    questions = []
    for question, has_image_flag in rows:
        question.__dict__["_has_image"] = bool(has_image_flag)
        questions.append(question)

    question_ids = [q.id for q in questions]

    if question_ids:
        all_options = (
            db.query(QuestionOption)
            .filter(QuestionOption.question_id.in_(question_ids))
            .order_by(QuestionOption.option_code)
            .all()
        )
        
        options_by_question_id = {}
        for opt in all_options:
            options_by_question_id.setdefault(opt.question_id, []).append(opt)

        for question in questions:
            question.options = options_by_question_id.get(question.id, [])

    return {
        "data": questions,
        "total": total
    }


@router.get("/coverage-summary", response_model=QuestionCoverageResponse)
def get_question_coverage_summary(
    subject_id: int = Query(...),
    only_mine: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)),
):
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Mata pelajaran tidak ditemukan")

    query = (
        apply_org_filter(
            db.query(
                Question.materi,
                Question.sub_materi,
                Question.fase,
                Question.kelas,
                Question.difficulty,
                func.count(Question.id).label("cnt"),
            ),
            Question,
            current_user,
        )
        .filter(
            Question.subject_id == subject_id,
            Question.is_active == True,
        )
    )
    if current_user.role == Role.GURU or only_mine:
        query = query.filter(Question.created_by == current_user.id)

    rows = query.group_by(
        Question.materi,
        Question.sub_materi,
        Question.fase,
        Question.kelas,
        Question.difficulty,
    ).all()

    total_questions = 0
    unclassified_count = 0
    grouped_counts: dict[tuple[str, str], dict] = {}

    for row in rows:
        cnt = int(row.cnt or 0)
        total_questions += cnt
        materi_clean = (row.materi or "").strip()
        sub_clean = (row.sub_materi or "").strip()

        if not materi_clean:
            unclassified_count += cnt
            continue

        key = (materi_clean.lower(), sub_clean.lower())
        bucket = grouped_counts.setdefault(
            key,
            {
                "materi": materi_clean,
                "sub_materi": sub_clean or "-",
                "fase": row.fase,
                "kelas": row.kelas,
                "total": 0,
                "EASY": 0,
                "MEDIUM": 0,
                "HARD": 0,
            },
        )
        bucket["total"] += cnt
        diff = (row.difficulty or "").strip().upper()
        if diff in ("EASY", "MEDIUM", "HARD"):
            bucket[diff] += cnt

    catalog = curriculum_catalog.find_subject_catalog(subject.name)
    catalog_items: list[TopicCoverageItem] = []
    matched_keys: set[tuple[str, str]] = set()

    if catalog:
        for elemen in catalog.get("elemen", []):
            materi_name = elemen["materi"]
            for sub_name, fase_name, kelas_name in elemen.get("topics", []):
                key = (materi_name.lower(), sub_name.lower())
                matched_keys.add(key)
                stats = grouped_counts.get(key)
                catalog_items.append(
                    TopicCoverageItem(
                        materi=materi_name,
                        sub_materi=sub_name,
                        fase=fase_name,
                        kelas=kelas_name,
                        in_catalog=True,
                        total_questions=stats["total"] if stats else 0,
                        easy_count=stats["EASY"] if stats else 0,
                        medium_count=stats["MEDIUM"] if stats else 0,
                        hard_count=stats["HARD"] if stats else 0,
                    )
                )

    other_items: list[TopicCoverageItem] = []
    for key, stats in grouped_counts.items():
        if key in matched_keys:
            continue
        other_items.append(
            TopicCoverageItem(
                materi=stats["materi"],
                sub_materi=stats["sub_materi"],
                fase=stats["fase"],
                kelas=stats["kelas"],
                in_catalog=False,
                total_questions=stats["total"],
                easy_count=stats["EASY"],
                medium_count=stats["MEDIUM"],
                hard_count=stats["HARD"],
            )
        )

    other_items.sort(key=lambda item: (-item.total_questions, item.materi, item.sub_materi))

    catalog_total_topics = len(catalog_items)
    catalog_covered_topics = sum(1 for item in catalog_items if item.total_questions > 0)
    catalog_missing_topics = catalog_total_topics - catalog_covered_topics

    return QuestionCoverageResponse(
        subject_id=subject.id,
        subject_name=subject.name,
        has_catalog=bool(catalog),
        total_questions=total_questions,
        unclassified_count=unclassified_count,
        catalog_total_topics=catalog_total_topics,
        catalog_covered_topics=catalog_covered_topics,
        catalog_missing_topics=catalog_missing_topics,
        catalog_items=catalog_items,
        other_items=other_items,
    )


def _suggest_empirical_difficulty(accuracy_percentage: float) -> str:
    if accuracy_percentage >= 70.0:
        return "EASY"
    if accuracy_percentage >= 30.0:
        return "MEDIUM"
    return "HARD"


@router.get("/difficulty-calibration", response_model=DifficultyCalibrationResponse)
def get_difficulty_calibration_suggestions(
    min_answers: int = Query(default=20, ge=5, le=500),
    subject_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    stats_query = apply_org_filter(
        db.query(
            Question.id,
            Question.question_text,
            Question.subject_id,
            Question.kelas,
            Question.difficulty,
            func.count(Answer.id).label("total_answered"),
            func.sum(
                case((Answer.is_correct == True, 1), else_=0)
            ).label("correct_count"),
        )
        .join(Answer, Answer.question_id == Question.id),
        Question,
        current_user,
    )
    if current_user.role == Role.GURU:
        stats_query = stats_query.filter(Question.created_by == current_user.id)
    if subject_id is not None:
        stats_query = stats_query.filter(Question.subject_id == subject_id)

    rows = (
        stats_query.group_by(
            Question.id,
            Question.question_text,
            Question.subject_id,
            Question.kelas,
            Question.difficulty,
        )
        .having(func.count(Answer.id) >= min_answers)
        .order_by(func.count(Answer.id).desc())
        .all()
    )

    subjects_by_id = {s.id: s.name for s in db.query(Subject).all()}
    items: list[DifficultyCalibrationItem] = []

    for row in rows:
        total_ans = int(row.total_answered or 0)
        if total_ans < min_answers:
            continue
        correct_cnt = int(row.correct_count or 0)
        accuracy = round(correct_cnt / total_ans * 100, 1)
        suggested = _suggest_empirical_difficulty(accuracy)
        current_diff = row.difficulty or "MEDIUM"
        if suggested == current_diff:
            continue
        items.append(
            DifficultyCalibrationItem(
                question_id=row.id,
                question_text=row.question_text,
                subject_name=subjects_by_id.get(row.subject_id, "-"),
                kelas=row.kelas,
                current_difficulty=current_diff,
                suggested_difficulty=suggested,
                total_answered=total_ans,
                correct_count=correct_cnt,
                accuracy_percentage=accuracy,
            )
        )
        if len(items) >= 50:
            break

    return DifficultyCalibrationResponse(
        min_answers=min_answers,
        items=items,
    )


@router.post(
    "/difficulty-calibration/apply",
    response_model=DifficultyCalibrationApplyResponse,
)
def apply_difficulty_calibration(
    payload: DifficultyCalibrationApplyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    if not payload.items:
        return DifficultyCalibrationApplyResponse(
            updated_count=0,
            message="Tidak ada soal yang dipilih untuk dikalibrasi.",
        )

    difficulty_by_id: dict[int, str] = {}
    for item in payload.items:
        normalized = curriculum_catalog.normalize_difficulty(item.difficulty)
        if normalized not in ALLOWED_DIFFICULTIES:
            raise HTTPException(
                status_code=400,
                detail=f"Tingkat kesulitan tidak valid untuk soal #{item.question_id}.",
            )
        difficulty_by_id[item.question_id] = normalized

    questions = (
        apply_org_filter(db.query(Question), Question, current_user)
        .filter(Question.id.in_(list(difficulty_by_id.keys())))
        .all()
    )

    updated_count = 0
    for question in questions:
        if not can_manage_content(current_user, question):
            continue
        if current_user.role == Role.GURU and question.created_by != current_user.id:
            continue
        new_diff = difficulty_by_id.get(question.id)
        if new_diff and question.difficulty != new_diff:
            question.difficulty = new_diff
            updated_count += 1

    db.commit()
    return DifficultyCalibrationApplyResponse(
        updated_count=updated_count,
        message=f"{updated_count} soal berhasil diperbarui tingkat kesulitannya.",
    )


@router.post(
    "/reclassify-difficulty-batch",
    response_model=DifficultyReclassifyBatchResponse,
)
async def reclassify_difficulty_batch(
    request_data: DifficultyReclassifyBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    base_query = apply_org_filter(
        db.query(Question).options(defer(Question.image_data)),
        Question,
        current_user,
    ).filter(
        Question.id > request_data.after_id
    )
    if current_user.role == Role.GURU:
        base_query = base_query.filter(Question.created_by == current_user.id)
    if request_data.subject_id is not None:
        base_query = base_query.filter(Question.subject_id == request_data.subject_id)

    if request_data.current_difficulty:
        target_diff = curriculum_catalog.normalize_difficulty(
            request_data.current_difficulty
        )
        if target_diff not in ALLOWED_DIFFICULTIES:
            raise HTTPException(
                status_code=400,
                detail="Filter tingkat kesulitan tidak valid.",
            )
        base_query = base_query.filter(Question.difficulty == target_diff)

    if request_data.skip_calibrated_min_answers > 0:
        calibrated_subq = (
            db.query(Answer.question_id)
            .group_by(Answer.question_id)
            .having(func.count(Answer.id) >= request_data.skip_calibrated_min_answers)
        )
        base_query = base_query.filter(~Question.id.in_(calibrated_subq))

    total_matching = base_query.count()
    if total_matching == 0:
        return DifficultyReclassifyBatchResponse(
            processed_count=0,
            changed_count=0,
            remaining_count=0,
            next_after_id=request_data.after_id,
            items=[],
            message="Tidak ada soal yang perlu dievaluasi ulang pada filter ini.",
        )

    batch_questions = (
        base_query.order_by(Question.id.asc()).limit(request_data.limit).all()
    )
    subject_ids = {q.subject_id for q in batch_questions}
    subjects_by_id = {
        s.id: s.name
        for s in db.query(Subject).filter(Subject.id.in_(subject_ids)).all()
    }

    prompt_items = [
        {
            "id": q.id,
            "subject_name": subjects_by_id.get(q.subject_id, "Umum"),
            "kelas": q.kelas,
            "fase": q.fase,
            "question_text": "\n".join(
                part.strip()
                for part in (q.stimulus_text, q.question_text)
                if part and part.strip()
            ),
        }
        for q in batch_questions
    ]
    prompt = curriculum_catalog.build_difficulty_reclassify_prompt(prompt_items)
    enforce_ai_daily_quota(db, current_user, action="AUTO_TAG_BATCH")
    ai_result = await ai_providers.call_active_provider(prompt, db, larger_output=True)
    parsed_items = _parse_auto_tag_items(ai_result)
    parsed_by_id = {}
    for item in parsed_items:
        qid = item.get("question_id")
        if qid is not None:
            try:
                parsed_by_id[int(qid)] = item
            except (TypeError, ValueError):
                continue

    result_items: list[DifficultyReclassifyItem] = []
    changed_count = 0

    for question in batch_questions:
        raw_item = parsed_by_id.get(question.id)
        if not raw_item:
            continue
        new_diff = curriculum_catalog.normalize_difficulty(raw_item.get("difficulty"))
        if new_diff not in ALLOWED_DIFFICULTIES:
            continue
        old_diff = question.difficulty or "MEDIUM"
        if new_diff != old_diff:
            question.difficulty = new_diff
            changed_count += 1
        result_items.append(
            DifficultyReclassifyItem(
                question_id=question.id,
                old_difficulty=old_diff,
                new_difficulty=new_diff,
            )
        )

    db.commit()
    next_after_id = batch_questions[-1].id
    remaining_count = max(0, total_matching - len(batch_questions))

    return DifficultyReclassifyBatchResponse(
        processed_count=len(result_items),
        changed_count=changed_count,
        remaining_count=remaining_count,
        next_after_id=next_after_id,
        items=result_items,
        message=(
            f"{len(result_items)} soal dievaluasi ({changed_count} berubah)"
            + (f", tersisa {remaining_count} soal." if remaining_count > 0 else ", selesai.")
        ),
    )


# =========================================================
# GET QUESTION
# =========================================================

@router.get(
    "/{question_id}",
    response_model=QuestionResponse
)
def get_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.DEMO_VIEWER)
    )
):

    question = (
        db.query(Question)
        .filter(
            Question.id == question_id
        )
        .first()
    )

    if not question:

        raise HTTPException(
            status_code=404,
            detail="Soal tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, question, detail="Soal tidak ditemukan")

    options = (
        db.query(QuestionOption)
        .filter(
            QuestionOption.question_id ==
            question.id
        )
        .order_by(
            QuestionOption.option_code
        )
        .all()
    )

    question.options = options

    return question


# =========================================================
# GENERATE SOAL DENGAN AI (OLLAMA)
#
# Endpoint ini TIDAK menyimpan apapun ke database. Ia hanya
# mengembalikan draft soal (bentuknya sama dengan QuestionCreate)
# supaya guru bisa memeriksa & mengedit di form biasa sebelum
# benar-benar disimpan lewat endpoint POST /api/questions yang
# sudah ada. Dengan begitu validasi & aturan bisnis tetap satu
# jalur, tidak ada jalur simpan baru yang terpisah.
# =========================================================

DIFFICULTY_LABELS = {
    "EASY": "mudah",
    "MEDIUM": "sedang",
    "HARD": "sulit",
}


def build_ai_prompt(
    subject_name: str,
    difficulty: str,
    materi: str,
    additional_instruction: str | None,
    with_image: bool = False,
    question_type: str = "MULTIPLE_CHOICE",
) -> str:

    difficulty_label = DIFFICULTY_LABELS.get(
        difficulty, difficulty.lower()
    )

    instruction_line = ""

    if additional_instruction and additional_instruction.strip():

        instruction_line = (
            "Instruksi tambahan dari guru: "
            + additional_instruction.strip()
        )

    # Dua blok di bawah ini HANYA disisipkan kalau guru mencentang
    # "Buat soal bergambar" (with_image=True). AI cuma diminta
    # MENDESKRIPSIKAN ilustrasi yang cocok lewat field
    # "image_description" -- TIDAK benar-benar membuat file gambar
    # (lihat catatan with_image di schemas.py). Guru tetap harus
    # menyiapkan/mengunggah gambar sungguhan sendiri.
    image_kind_word = " BERGAMBAR" if with_image else ""

    image_instruction_line = (
        '- Ilustrasi / Gambar: Buat deskripsi visual atau ilustrasi '
        'yang sangat jelas dan spesifik pada field "image_description" '
        'untuk membantu siswa memahami soal (misalnya diagram organ '
        'pernapasan, skema aliran darah, dll.).\n'
        if with_image else ""
    )

    stimulus_field_line = (
        '  "stimulus_text": "Opsional: teks perintah, deskripsi, atau bacaan pengantar sebelum gambar/pertanyaan (isi null jika tidak diperlukan)",\n'
    )

    image_field_line = stimulus_field_line + (
        '  "image_description": "Deskripsi visual/ilustrasi yang '
        'mendampingi soal untuk digambar atau dicari asetnya",\n'
        if with_image else ""
    )

    curriculum_instruction = curriculum_catalog.format_curriculum_instruction(subject_name)

    if question_type == "TRUE_FALSE":
        return f"""Bertindaklah sebagai Ahli Penyusun Kurikulum dan Pembuat Soal Evaluasi Pendidikan (TKA / Tes Kompetensi Akademik) untuk tingkat SD Kelas 6.
Tolong buatkan SATU butir soal Pilihan Ganda Kompleks (Kategori Benar-Salah){image_kind_word} untuk mata pelajaran {subject_name}, dengan topik materi: "{materi.strip()}".

Setiap soal harus mengikuti struktur dan kriteria berikut:
- Tingkat kesulitan: {difficulty_label}
{image_instruction_line}- Stimulus: Berikan narasi, kasus pendek, teks informasi, atau ilustrasi situasi yang kontekstual dan menarik untuk anak kelas 6 SD. (MAKSIMAL 2 kalimat di dalam question_text).
- Format Teks & Instruksi: Di bawah stimulus, berikan kalimat instruksi (contoh: "Tentukan apakah pernyataan berikut benar atau salah berdasarkan teks di atas.").
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali. Tulis pecahan dan operasi hitung dalam bentuk teks biasa (contoh: "2 1/4 bagian", "3 x 4").
- Pernyataan: Buatlah TEPAT 4 pernyataan (options) terpisah yang berkaitan dengan stimulus tersebut. Tuliskan teks pernyataannya langsung di dalam array `options`.
- Pembahasan: JANGAN menyebut abjad opsi (seperti "Jawaban A" atau "Opsi 1"), karena urutan akan diacak sistem. Sebutkan langsung isi teks/nilainya dalam penjelasan.
{instruction_line}
- {curriculum_instruction}

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, dengan format persis seperti ini:
{{
{image_field_line}  "question_text": "Tuliskan narasi stimulus/kasus diikuti dengan kalimat instruksinya di sini (gabungkan jadi satu string panjang).",
  "materi": "Nama elemen materi",
  "sub_materi": "Nama sub materi/topik",
  "fase": "Fase C",
  "kelas": "Kelas 6",
  "options": [
    {{"option_code": "1", "option_text": "...", "is_correct": true}},
    {{"option_code": "2", "option_text": "...", "is_correct": false}},
    {{"option_code": "3", "option_text": "...", "is_correct": true}},
    {{"option_code": "4", "option_text": "...", "is_correct": false}}
  ],
  "explanation": "Berikan penjelasan singkat dan logis mengapa masing-masing pernyataan tersebut benar atau salah."
}}"""

    elif question_type == "MULTIPLE_RESPONSE":
        return f"""Bertindaklah sebagai Ahli Penyusun Kurikulum dan Pembuat Soal Evaluasi Pendidikan (TKA / Tes Kompetensi Akademik) untuk tingkat SD Kelas 6.
Tolong buatkan SATU butir soal Pilihan Ganda Kompleks (jawaban benar bisa lebih dari satu){image_kind_word} untuk mata pelajaran {subject_name}, dengan topik materi: "{materi.strip()}".

Setiap soal harus mengikuti struktur dan kriteria berikut:
- Tingkat kesulitan: {difficulty_label}
{image_instruction_line}- Stimulus: Berikan narasi, kasus pendek, teks informasi, atau ilustrasi situasi yang kontekstual dan menarik untuk anak kelas 6 SD. (MAKSIMAL 2 kalimat di dalam question_text).
- Format Teks & Tanya: Di bawah stimulus, berikan kalimat tanya/instruksi yang jelas di bagian akhir teks (contoh: "Manakah pernyataan di bawah ini yang benar? Jawaban bisa lebih dari satu.").
- Kualitas Bahasa: Menggunakan bahasa Indonesia baku, logis, dan ramah anak.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali. Tulis pecahan dan operasi hitung dalam bentuk teks biasa (contoh: "2 1/4 bagian", "3 x 4").
- Pilihan Jawaban: Buatlah TEPAT 4 pilihan jawaban (1, 2, 3, 4) yang berisi teks berbeda satu sama lain.
- Pembahasan: JANGAN menyebut kode opsi (seperti "Jawaban 1" atau "Opsi 2"), karena urutan akan diacak sistem. Sebutkan langsung isi teks/nilainya dalam penjelasan.
{instruction_line}
- {curriculum_instruction}

PENTING: Karena ini soal Pilihan Ganda Kompleks, HARUS ADA LEBIH DARI SATU jawaban yang benar (is_correct: true). Tandai mana saja opsi yang benar. Sertakan juga pembahasan singkat yang logis.

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, dengan format persis seperti ini:
{{
{image_field_line}  "question_text": "Tuliskan narasi stimulus/cerita diikuti dengan kalimat pertanyaannya di sini.",
  "materi": "Nama elemen materi",
  "sub_materi": "Nama sub materi/topik",
  "fase": "Fase C",
  "kelas": "Kelas 6",
  "options": [
    {{"option_code": "1", "option_text": "...", "is_correct": true}},
    {{"option_code": "2", "option_text": "...", "is_correct": false}},
    {{"option_code": "3", "option_text": "...", "is_correct": true}},
    {{"option_code": "4", "option_text": "...", "is_correct": false}}
  ],
  "explanation": "Berikan penjelasan singkat dan logis mengapa opsi-opsi tersebut adalah jawaban yang tepat."
}}"""

    # Default MULTIPLE_CHOICE prompt
    return f"""Bertindaklah sebagai Ahli Penyusun Kurikulum dan Pembuat Soal Evaluasi Pendidikan (TKA / Tes Kompetensi Akademik) untuk tingkat SD Kelas 6.
Tolong buatkan SATU butir soal Pilihan Ganda{image_kind_word} untuk mata pelajaran {subject_name}, dengan topik materi: "{materi.strip()}".

Setiap soal harus mengikuti struktur dan kriteria berikut:
- Tingkat kesulitan: {difficulty_label}
{image_instruction_line}- Stimulus: Berikan narasi, kasus pendek, teks informasi, atau ilustrasi situasi yang kontekstual dan menarik untuk anak kelas 6 SD. (MAKSIMAL 2 kalimat di dalam question_text).
- Format Teks & Tanya: Di bawah stimulus, berikan kalimat tanya yang jelas di bagian akhir teks. Hindari kalimat pembuka yang kaku seperti "Baca teks berikut:".
- Kualitas Bahasa: Menggunakan bahasa Indonesia baku, logis, dan ramah anak.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali (tanda $, \\frac{{a}}{{b}}, \\times, \\div, \\sqrt, \\^, dan sejenisnya) di question_text maupun options. Tulis pecahan dan operasi hitung dalam bentuk teks biasa (contoh: "2 1/4 bagian", "3 x 4", "5\u00b2").
- Pilihan Jawaban: Keempat pilihan (A-D) harus berisi teks yang BERBEDA satu sama lain, jangan ada dua pilihan dengan isi yang sama persis atau hanya beda kata sedikit tapi maknanya identik.
- Pembahasan: JANGAN menyebut abjad opsi (seperti "Jawaban A" atau "Opsi B"), karena urutan A-D akan diacak otomatis oleh sistem. Sebutkan langsung isi teks/nilainya dalam penjelasan.
{instruction_line}
- {curriculum_instruction}

Soal harus memiliki tepat 4 pilihan jawaban dengan kode A, B, C, D, dan hanya SATU pilihan yang benar. Sertakan juga pembahasan singkat yang menjelaskan kenapa jawaban itu benar.

PENTING - urutan berpikir: Tentukan dan HITUNG dulu jawaban yang benar secara matematis/logis SEBELUM menuliskan seluruh pilihan (A-D). Setelah itu, isi "correct_answer_text" dengan teks jawaban benar itu (harus SAMA PERSIS, kata demi kata, dengan salah satu "option_text" di bawah) — field ini dipakai sistem untuk pengecekan konsistensi otomatis, jadi wajib identik.

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, dengan format persis seperti ini:
{{
{image_field_line}  "question_text": "Tuliskan narasi cerita atau stimulus diikuti dengan kalimat tanya di sini.",
  "materi": "Nama elemen materi",
  "sub_materi": "Nama sub materi/topik",
  "fase": "Fase C",
  "kelas": "Kelas 6",
  "correct_answer_text": "isi jawaban yang benar, sama persis dengan salah satu option_text di bawah",
  "options": [
    {{"option_code": "A", "option_text": "...", "is_correct": false}},
    {{"option_code": "B", "option_text": "...", "is_correct": false}},
    {{"option_code": "C", "option_text": "...", "is_correct": true}},
    {{"option_code": "D", "option_text": "...", "is_correct": false}}
  ],
  "explanation": "Berikan penjelasan singkat dan logis mengapa jawaban tersebut benar."
}}"""


# Pemanggilan AI (Ollama/Gemini/dst) sekarang generik lewat
# ai_providers.call_active_provider() — lihat backend/ai_providers.py.
# Router ini tidak perlu tahu provider mana yang aktif atau
# bagaimana cara memanggilnya.


# =========================================================
# BERSIHKAN NOTASI LATEX DARI HASIL AI
#
# build_ai_prompt() di atas sudah eksplisit meminta AI tidak
# memakai LaTeX, tapi ini TIDAK dijamin selalu dipatuhi — model
# lokal (Ollama) sudah pernah terbukti tidak konsisten mengikuti
# instruksi format (lihat catatan JSON di call_ollama_provider),
# dan model manapun cenderung "reflex" memakai LaTeX untuk soal
# pecahan/hitungan karena itu pola paling umum di data latihnya.
#
# Aplikasi ini TIDAK punya renderer LaTeX di mana pun (form Bank
# Soal cuma <textarea> biasa, halaman siswa mengerjakan tryout
# juga menampilkan question_text apa adanya) — jadi kalau notasi
# LaTeX lolos sampai tersimpan, siswa SD akan melihat teks mentah
# seperti "$2 \\frac{1}{4}$" alih-alih pecahan yang bisa dibaca.
#
# Fungsi ini jadi lapisan pertahanan kedua: menyapu pola LaTeX
# paling umum untuk materi SD (pecahan, akar, kali, bagi, persen,
# delimiter $...$) jadi teks biasa, dijalankan otomatis pada
# question_text, tiap option_text, dan explanation sebelum
# dikembalikan sebagai draft ke guru.
# =========================================================

# \frac{a}{b} DAN varian gaya LaTeX lain yang sering dipakai model AI
# secara bergantian untuk hal yang sama: \dfrac (display style, pecahan
# ditampilkan lebih besar) dan \tfrac (text style, lebih kecil). Ketiganya
# secara visual sama-sama berarti "a per b" untuk kebutuhan aplikasi ini.
_LATEX_FRAC_PATTERN = re.compile(
    r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}"
)
_LATEX_SQRT_PATTERN = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_LATEX_TEXT_PATTERN = re.compile(r"\\text\s*\{([^{}]*)\}")

# Eksponen gaya LaTeX: x^2 atau x^{12} -> ditangkap bagian "2"/"12"-nya
# saja (grup 1), lalu diubah ke superscript unicode oleh
# _to_superscript() di bawah. Tanda "^" itu sendiri (di luar grup)
# otomatis hilang karena diganti oleh hasil sub().
_LATEX_EXPONENT_PATTERN = re.compile(r"\^\{?(-?\d+)\}?")

# Peta digit biasa -> karakter superscript Unicode (bukan markup,
# jadi tampil benar di textarea/HTML/PDF mana pun tanpa renderer).
_SUPERSCRIPT_MAP = str.maketrans(
    "0123456789-",
    "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b",
)


def _to_superscript(match: re.Match) -> str:
    return match.group(1).translate(_SUPERSCRIPT_MAP)


def _clean_ai_math_notation(text: str) -> str:

    if not text:
        return text

    # \frac{1}{4} -> 1/4  (termasuk "2 \frac{1}{4}" -> "2 1/4")
    text = _LATEX_FRAC_PATTERN.sub(r"\1/\2", text)

    # x^2 atau x^{2} -> x²
    text = _LATEX_EXPONENT_PATTERN.sub(_to_superscript, text)

    # \sqrt{9} -> akar(9)
    text = _LATEX_SQRT_PATTERN.sub(r"akar(\1)", text)

    # \text{sisa} -> sisa
    text = _LATEX_TEXT_PATTERN.sub(r"\1", text)

    # Simbol operasi hitung umum
    text = text.replace("\\times", "x")
    text = text.replace("\\cdot", "x")
    text = text.replace("\\div", ":")
    text = text.replace("\\%", "%")

    # Delimiter mode matematika LaTeX ($...$, $$...$$, \(...\), \[...\])
    text = text.replace("$$", "").replace("$", "")
    text = text.replace("\\(", "").replace("\\)", "")
    text = text.replace("\\[", "").replace("\\]", "")

    # Rapikan spasi ganda yang mungkin muncul akibat penghapusan di atas
    text = re.sub(r"[ \t]{2,}", " ", text)

    return text.strip()


# =========================================================
# VERIFIKASI KONSISTENSI JAWABAN (lapisan pertahanan tambahan)
#
# LATAR BELAKANG: correct_count != 1 (di bawah) cuma memastikan
# AI menandai TEPAT SATU opsi sebagai `is_correct: true` — itu
# validasi STRUKTUR. Tapi AI (LLM manapun, Ollama atau Gemini)
# kadang menghasilkan pembahasan ("explanation") yang perhitungan-
# nya benar, namun secara tidak sengaja menandai opsi yang SALAH
# sebagai is_correct=true (inkonsistensi/halusinasi internal model
# itu sendiri) — jadi lolos validasi struktur tapi kunci jawabannya
# tetap salah. Guru yang tidak sempat menghitung ulang manual bisa
# tidak sadar sampai siswa mengerjakan.
#
# STRATEGI (2 TAHAP, supaya tidak selalu menambah biaya/latensi
# panggilan AI ekstra di SETIAP generate soal):
#
#   TAHAP 1 (_check_self_consistency, GRATIS, tanpa panggilan AI
#   tambahan): build_ai_prompt() di atas sudah meminta AI menulis
#   field "correct_answer_text" — jawaban benar versi AI itu sendiri
#   — SEBELUM menyusun daftar opsi. Kita tinggal cocokkan teks itu
#   dengan teks opsi yang ditandai is_correct=true, dari RESPONS
#   YANG SAMA, tanpa network call tambahan. Kalau cocok -> dianggap
#   konsisten, SELESAI (tidak lanjut ke tahap 2). Kalau tidak cocok
#   (atau field-nya kosong) -> baru dianggap "mencurigakan".
#   Catatan jujur: karena masih dari satu forward-pass yang sama,
#   deteksi ini lebih lemah dari verifikasi independen — kalau
#   model konsisten salah di kedua bagian, tidak akan ketangkap.
#
#   TAHAP 2 (_verify_answer_consistency, BERBAYAR, cuma dijalankan
#   kalau tahap 1 mencurigakan): panggil ulang provider AI dengan
#   prompt terpisah yang HANYA berisi teks soal + pilihan (tanpa
#   info opsi mana yang benar), minta dihitung ulang dari awal.
#   Ini yang menghasilkan warning final yang ditampilkan ke guru.
#
# Dengan pola ini, panggilan AI ekstra (tahap 2) hanya terjadi pada
# generate yang memang terindikasi bermasalah, bukan di setiap kali
# tombol "Generate Soal" ditekan.
#
# Di kedua tahap, kalau prosesnya sendiri gagal (timeout, JSON tidak
# valid, dsb), verifikasi DILEWATI SAJA (bukan menggagalkan generate
# soal utama) — ini cuma lapisan tambahan, bukan syarat wajib.
# =========================================================

def _normalize_answer_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _check_self_consistency(
    ai_result: dict,
    options: list[dict],
) -> bool:
    """
    TAHAP 1 (gratis). Mengembalikan True kalau ADA indikasi
    mencurigakan (correct_answer_text tidak cocok / kosong) —
    artinya tahap 2 (panggilan AI ekstra) perlu dijalankan.
    Mengembalikan False kalau correct_answer_text sudah cocok
    persis dengan opsi yang ditandai benar (tahap 2 dilewati).
    """

    correct_answer_text = _clean_ai_math_notation(
        str(ai_result.get("correct_answer_text", "")).strip()
    )

    if not correct_answer_text:
        # AI tidak mengisi field ini -> tidak ada dasar untuk
        # memastikan konsisten, anggap mencurigakan supaya lanjut
        # ke tahap 2 (lebih aman daripada diam-diam dilewati).
        return True

    flagged_option = next(
        (option for option in options if option["is_correct"]),
        None,
    )

    if not flagged_option:
        return True

    return _normalize_answer_text(correct_answer_text) != (
        _normalize_answer_text(flagged_option["option_text"])
    )


def _build_verification_prompt(
    question_text: str,
    options: list[dict],
) -> str:

    options_text = "\n".join(
        f"{option['option_code']}. {option['option_text']}"
        for option in options
    )

    return f"""Anda adalah pemeriksa soal yang teliti. Berikut sebuah soal pilihan ganda beserta pilihan jawabannya (TANPA diberi tahu mana yang benar). Hitung/analisis sendiri dari awal, lalu tentukan SATU huruf pilihan yang paling benar.

Soal:
{question_text}

Pilihan:
{options_text}

Jawab HANYA dengan JSON valid, tanpa teks lain, format persis:
{{"correct_option_code": "A"}}"""


async def _verify_answer_consistency(
    db: Session,
    question_text: str,
    options: list[dict],
    flagged_code: str,
) -> str | None:
    """
    TAHAP 2 (panggilan AI ekstra). Mengembalikan pesan warning (str)
    kalau verifikasi ulang tidak sepakat dengan opsi yang sudah
    ditandai benar, atau None kalau sepakat / verifikasi tidak bisa
    dijalankan.
    """

    verification_prompt = _build_verification_prompt(
        question_text, options
    )

    try:

        verification_result = await ai_providers.call_active_provider(
            verification_prompt, db
        )

        verified_code = str(
            verification_result.get("correct_option_code", "")
        ).strip().upper()

    except Exception:

        # Verifikasi cuma lapisan tambahan — kalau gagal (provider
        # error/timeout/JSON tidak valid), jangan gagalkan proses
        # generate soal utama yang sudah berhasil.
        logger.warning(
            "Verifikasi konsistensi jawaban AI (tahap 2) gagal "
            "dijalankan, dilewati.",
            exc_info=True,
        )

        return None

    if verified_code not in get_allowed_options(question_type):
        # Verifier tidak menjawab format yang diminta -> tidak
        # cukup andal untuk dijadikan dasar warning, lewati saja.
        return None

    if verified_code == flagged_code:
        return None

    return (
        "Verifikasi otomatis mendeteksi kemungkinan pembahasan "
        f"TIDAK konsisten dengan kunci jawaban: opsi yang ditandai "
        f"benar adalah {flagged_code}, tapi pengecekan ulang oleh AI "
        f"mengarah ke opsi {verified_code}. Mohon hitung/periksa "
        "ulang manual sebelum menyimpan soal ini."
    )


@router.post(
    "/ai-generate/prompt",
    response_model=AIPromptPreviewResponse
)
async def preview_ai_prompt(
    request_data: AIQuestionGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):
    """
    Menyusun teks prompt dari form (mata pelajaran, kesulitan,
    materi, instruksi tambahan) TANPA memanggil Ollama. Dipakai
    frontend untuk menampilkan prompt ke guru supaya bisa
    diperiksa/diedit dulu sebelum tombol "Generate Soal" yang
    sebenarnya ditekan.
    """

    if request_data.difficulty not in ALLOWED_DIFFICULTIES:

        raise HTTPException(
            status_code=400,
            detail="Tingkat kesulitan tidak valid"
        )

    if not request_data.materi.strip():

        raise HTTPException(
            status_code=400,
            detail="Materi / lingkup soal wajib diisi"
        )

    subject = (
        db.query(Subject)
        .filter(
            Subject.id == request_data.subject_id
        )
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

    prompt = build_ai_prompt(
        subject_name=subject.name,
        difficulty=request_data.difficulty,
        materi=request_data.materi,
        additional_instruction=request_data.additional_instruction,
        with_image=request_data.with_image,
        question_type=request_data.question_type,
    )

    return AIPromptPreviewResponse(prompt=prompt)


@router.post(
    "/ai-generate",
    response_model=AIQuestionGenerateResponse
)
async def generate_question_ai(
    request_data: AIQuestionGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    if request_data.difficulty not in ALLOWED_DIFFICULTIES:

        raise HTTPException(
            status_code=400,
            detail="Tingkat kesulitan tidak valid"
        )

    if not request_data.materi.strip():

        raise HTTPException(
            status_code=400,
            detail="Materi / lingkup soal wajib diisi"
        )

    subject = (
        db.query(Subject)
        .filter(
            Subject.id == request_data.subject_id
        )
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

    # Kalau guru sudah memeriksa/mengedit prompt di langkah
    # preview, pakai teks itu apa adanya. Kalau tidak (mis. guru
    # skip langsung generate tanpa buka preview), tetap susun
    # otomatis seperti sebelumnya supaya endpoint ini tidak
    # bergantung mutlak pada langkah preview.
    if request_data.prompt and request_data.prompt.strip():

        prompt = request_data.prompt.strip()

    else:

        prompt = build_ai_prompt(
            subject_name=subject.name,
            difficulty=request_data.difficulty,
            materi=request_data.materi,
            additional_instruction=request_data.additional_instruction,
            with_image=request_data.with_image,
            question_type=request_data.question_type,
        )

    enforce_ai_daily_quota(db, current_user, action="GENERATE_QUESTION")

    ai_result = await ai_providers.call_active_provider(prompt, db)

    # -----------------------------------------------------
    # Validasi bentuk hasil AI. Guru tetap akan memeriksa &
    # bisa mengedit semuanya di form sebelum menyimpan, tapi
    # kita pastikan dulu strukturnya (4 opsi A-D) benar supaya
    # tidak ditolak lagi saat disimpan lewat endpoint biasa.
    # -----------------------------------------------------

    question_text = _clean_ai_math_notation(
        str(ai_result.get("question_text", "")).strip()
    )

    if not question_text:

        raise HTTPException(
            status_code=502,
            detail="AI tidak menghasilkan teks soal. Coba generate ulang."
        )

    raw_options = ai_result.get("options", [])

    if not isinstance(raw_options, list):
        raise HTTPException(
            status_code=502,
            detail="Format pilihan jawaban dari AI tidak valid. Coba generate ulang."
        )

    if request_data.question_type == "TRUE_FALSE":
        if len(raw_options) < 2:
            raise HTTPException(
                status_code=502,
                detail="AI tidak menghasilkan minimal 2 pernyataan. Coba generate ulang."
            )
    else:
        if len(raw_options) != len(get_allowed_options(request_data.question_type)):
            raise HTTPException(
                status_code=502,
                detail=(
                    f"AI tidak menghasilkan {len(get_allowed_options(request_data.question_type))} pilihan "
                    "jawaban. Coba generate ulang."
                )
            )

    options = []
    seen_codes = set()
    seen_texts = set()
    correct_count = 0

    for raw_option in raw_options:

        if not isinstance(raw_option, dict):

            raise HTTPException(
                status_code=502,
                detail=(
                    "Format pilihan jawaban dari AI tidak valid. "
                    "Coba generate ulang."
                )
            )

        code = str(
            raw_option.get("option_code", "")
        ).strip().upper()

        text = _clean_ai_math_notation(
            str(raw_option.get("option_text", "")).strip()
        )

        is_correct = bool(
            raw_option.get("is_correct", False)
        )

        if not text:
            raise HTTPException(
                status_code=502,
                detail="Format pilihan jawaban dari AI tidak valid. Coba generate ulang."
            )

        if request_data.question_type == "TRUE_FALSE":
            if code in seen_codes:
                raise HTTPException(
                    status_code=502,
                    detail="Format pilihan jawaban dari AI tidak valid (kode ganda). Coba generate ulang."
                )
        else:
            if code not in get_allowed_options(request_data.question_type) or code in seen_codes:
                raise HTTPException(
                    status_code=502,
                    detail="Format pilihan jawaban dari AI tidak valid (kode tidak A-D). Coba generate ulang."
                )

        # Normalisasi teks (huruf kecil semua, spasi berlebih
        # dirapikan) sebelum dibandingkan, supaya "Matahari" dan
        # "matahari " tetap terdeteksi sebagai jawaban yang sama.
        normalized_text = " ".join(text.lower().split())

        if normalized_text in seen_texts:

            raise HTTPException(
                status_code=502,
                detail=(
                    "AI menghasilkan dua pilihan jawaban dengan teks "
                    "yang sama. Coba generate ulang."
                )
            )

        seen_texts.add(normalized_text)

        seen_codes.add(code)

        if is_correct:
            correct_count += 1

        options.append({
            "option_code": code,
            "option_text": text,
            "is_correct": is_correct,
        })

    if request_data.question_type != "TRUE_FALSE":
        if seen_codes != set(get_allowed_options(request_data.question_type)):
            raise HTTPException(
                status_code=502,
                detail=(
                    "Pilihan jawaban dari AI tidak lengkap (harus A-D). "
                    "Coba generate ulang."
                )
            )

        # -----------------------------------------------------
        # Pastikan AI menandai TEPAT SATU jawaban benar.
        # -----------------------------------------------------

        if request_data.question_type == "MULTIPLE_CHOICE":
            if correct_count != 1:
                raise HTTPException(
                    status_code=502,
                    detail=(
                        "AI menghasilkan jumlah jawaban benar yang tidak valid "
                        f"({correct_count} opsi ditandai benar, seharusnya tepat "
                        "1). Coba generate ulang."
                    )
                )
        elif request_data.question_type == "MULTIPLE_RESPONSE":
            if correct_count < 1:
                raise HTTPException(
                    status_code=502,
                    detail=(
                        "AI menghasilkan jumlah jawaban benar yang tidak valid "
                        f"({correct_count} opsi ditandai benar, seharusnya minimal "
                        "1). Coba generate ulang."
                    )
                )

    # -----------------------------------------------------
    # Acak urutan opsi & tulis ulang kode A-D berdasarkan urutan
    # baru itu. Tanpa ini, posisi jawaban benar mengikuti apa
    # adanya keluaran AI, yang cenderung bias ke posisi tertentu
    # (mis. sering di C) — siswa bisa menebak pola tanpa paham
    # materi. random.shuffle() menjamin distribusi yang jauh
    # lebih adil dibanding mengandalkan variasi dari model AI.
    # -----------------------------------------------------

    random.shuffle(options)

    for index, option in enumerate(options):
        if request_data.question_type == "TRUE_FALSE":
            option["option_code"] = str(index + 1)
        else:
            option["option_code"] = get_allowed_options(request_data.question_type)[index]

    explanation = _clean_ai_math_notation(
        str(ai_result.get("explanation", "")).strip()
    ) or None

    # Cuma diambil kalau guru memang mencentang "Buat soal
    # bergambar" -- kalau tidak, abaikan meskipun AI entah kenapa
    # tetap mengembalikan field ini (jangan sampai deskripsi
    # nyasar muncul untuk soal yang tidak diminta bergambar).
    image_description = None

    if request_data.with_image:

        image_description = str(
            ai_result.get("image_description", "")
        ).strip() or None

    # -----------------------------------------------------
    # Verifikasi konsistensi jawaban, 2 tahap (lihat penjelasan
    # lengkap di komentar _check_self_consistency /
    # _verify_answer_consistency di atas):
    #   Tahap 1 (gratis) dulu -> tahap 2 (panggilan AI ekstra)
    #   HANYA kalau tahap 1 mencurigakan. Tidak memblokir — cuma
    #   menambahkan warning ke draft yang dikembalikan.
    # -----------------------------------------------------

    consistency_warning = None

    if request_data.question_type == "MULTIPLE_CHOICE":
        flagged_code = next(
            option["option_code"]
            for option in options
            if option["is_correct"]
        )

        if _check_self_consistency(ai_result, options):
            consistency_warning = await _verify_answer_consistency(
                db, question_text, options, flagged_code,
            )

    tags = curriculum_catalog.normalize_curriculum_tags(
        subject.name,
        ai_result.get("materi"),
        ai_result.get("sub_materi"),
        ai_result.get("fase"),
        ai_result.get("kelas"),
    )

    stimulus_text_raw = ai_result.get("stimulus_text")
    stimulus_text = (
        stimulus_text_raw.strip()
        if isinstance(stimulus_text_raw, str) and stimulus_text_raw.strip()
        else None
    )

    return AIQuestionGenerateResponse(
        subject_id=subject.id,
        stimulus_text=stimulus_text,
        question_text=question_text,
        image_position="AFTER_STIMULUS",
        question_type=request_data.question_type,
        difficulty=request_data.difficulty,
        explanation=explanation,
        materi=tags["materi"],
        sub_materi=tags["sub_materi"],
        fase=tags["fase"],
        kelas=tags["kelas"],
        points=1,
        options=options,
        image_description=image_description,
        consistency_warning=consistency_warning,
    )


# =========================================================
# PEMBAHASAN DENGAN AI (tombol di form Tambah/Edit Soal)
#
# Membuat DRAF pembahasan untuk soal yang sedang diisi/diedit guru --
# TANPA diberi tahu jawaban mana yang sudah ditandai benar di form
# (kalaupun ada). AI menghitung/menyimpulkan sendiri dari nol, sama
# seperti _build_verification_prompt di atas, TAPI sekaligus diminta
# menuliskan pembahasannya (bukan cuma kode opsi).
#
# Alurnya sengaja dibalik dari versi sebelumnya: guru bisa membuat
# pembahasan LEBIH DULU (sebelum menandai jawaban benar), membaca
# kesimpulan AI di teks pembahasannya (yang menyebutkan hurufnya),
# lalu menandai pilihan yang benar secara MANUAL. Supaya guru tidak
# menimpa pembahasan yang sudah ada tanpa sadar, tombolnya otomatis
# nonaktif kalau kolom Pembahasan sudah terisi (lihat blockReason di
# ExplanationField.jsx) -- jadi endpoint ini sendiri tidak perlu
# memvalidasi itu.
#
# Pola sama dengan generate_question_ai(): endpoint ini HANYA
# mengembalikan draf -- TIDAK menyimpan apa pun. Draf mengisi kolom
# Pembahasan di form, guru memeriksanya, lalu menyimpan lewat
# endpoint biasa (POST/PUT /api/questions).
#
# Inputnya diambil dari ISI FORM (bukan dari database) supaya cocok
# dengan editan yang belum disimpan dan tetap jalan di mode Tambah.
#
# Soal BERGAMBAR sengaja tidak didukung (tombol di frontend
# dinonaktifkan): provider AI yang dipakai adalah model teks yang
# tidak bisa melihat gambar, jadi pembahasannya bisa meleset.
#
# Keluarannya pendek, jadi memakai call_active_provider() tanpa
# larger_output (Ollama num_predict 600 & timeout 120 detik, Gemini
# 60 detik) -- jauh lebih cepat daripada generate soal.
# =========================================================

MAX_EXPLANATION_CHARS = 4000


def build_explanation_prompt(
    subject_name: str | None,
    question_text: str,
    options: list[tuple[str, str]],
    question_type: str = "MULTIPLE_CHOICE",
    detail_level: str = "short",
) -> str:
    options_block = "\n".join(
        f"{code}. {text}" for code, text in options
    )

    subject_part = f" mata pelajaran {subject_name}" if subject_name else ""

    if detail_level == "detailed":
        if question_type == "MULTIPLE_CHOICE":
            instruction_text = (
                "Tulis pembahasan secara mendalam, terperinci, dan sangat terstruktur. "
                "Susun pembahasan Anda mematuhi format berikut ini:\n"
                "1. **Kunci Jawaban:** (Sebutkan opsi yang benar secara lugas di awal, misal: 'Jawaban Benar: B').\n"
                "2. **Konsep Dasar:** (Jelaskan secara singkat konsep, teori, atau rumus yang digunakan).\n"
                "3. **Langkah Penyelesaian:** (Uraikan proses perhitungan atau penalaran secara step-by-step).\n"
                "4. **Kesimpulan Singkat:** (Berikan SATU kalimat kesimpulan akhir tanpa mengulang-ulang frasa 'Jadi jawaban yang tepat...').\n"
                "5. **Analisis Opsi Lain (Opsional):** (Jelaskan secara singkat mengapa opsi pengecoh salah).\n"
                "PASTIKAN seluruh alur pembahasan ini digabungkan ke dalam SATU teks panjang di dalam field 'explanation' (PENTING: JANGAN menekan tombol enter/baris baru secara langsung! Gunakan teks literal \\n untuk memisahkan baris agar format JSON tetap valid)."
            )
        elif question_type == "TRUE_FALSE":
            instruction_text = (
                "Tulis pembahasan secara mendalam, padat, dan langsung ke intinya. "
                "Hindari membuat paragraf panjang yang bertele-tele dan jangan menggunakan sapaan pembuka. "
                "Susun pembahasan Anda mematuhi format berikut ini:\n"
                "1. **Konsep Dasar:** (Jelaskan 1-2 kalimat singkat tentang konsep dasar, rumus utama, atau perhitungan awal yang dibutuhkan untuk soal ini).\n"
                "2. **Pembahasan Pernyataan:** (Bahas setiap pernyataan secara berurutan. Sebutkan status BENAR atau SALAH dengan tegas, lalu jelaskan singkat 1 kalimat alasan/buktinya).\n"
                "PASTIKAN seluruh alur pembahasan ini digabungkan ke dalam SATU teks panjang di dalam field 'explanation' (PENTING: JANGAN menekan tombol enter/baris baru secara langsung! Gunakan teks literal \\n untuk memisahkan baris agar format JSON tetap valid)."
            )
        else:
            instruction_text = (
                "Tulis pembahasan secara mendalam, padat, dan langsung ke intinya (to the point). "
                "Jangan bertele-tele dan gunakan gaya bahasa yang mudah dipahami. "
                "Susun pembahasan Anda mematuhi format berikut ini:\n"
                "1. **Kunci Jawaban:** (Sebutkan semua opsi yang benar).\n"
                "2. **Konsep Dasar:** (Jelaskan 1-2 kalimat konsep utama atau rumus singkat yang dipakai).\n"
                "3. **Analisis Pilihan Benar:** (Bahas tiap opsi benar sebagai poin terpisah dan jelaskan singkat dengan angka/logika mengapa opsi ini benar).\n"
                "4. **Analisis Pilihan Salah:** (Bahas tiap opsi salah sebagai poin terpisah dan jelaskan singkat mengapa opsi ini salah).\n"
                "PASTIKAN seluruh alur pembahasan ini digabungkan ke dalam SATU teks panjang di dalam field 'explanation' (PENTING: JANGAN menekan tombol enter/baris baru secara langsung! Gunakan teks literal \\n untuk memisahkan baris agar format JSON tetap valid)."
            )
    else:
        if question_type == "MULTIPLE_CHOICE":
            instruction_text = (
                "Tulis pembahasan sangat singkat, padat, dan to the point. "
                "Jangan menggabungkan banyak angka/perhitungan ke dalam satu kalimat paragraf panjang. "
                "Gunakan simbol matematika baku (seperti +, -, ×, =, dsb.) dan pisahkan tiap langkah perhitungan ke baris baru.\n"
                "Susun pembahasan Anda mematuhi format berikut ini:\n"
                "**Jawaban Benar:** [Huruf Opsi]\n\n"
                "**Alasan Singkat:**\n"
                "- [Langkah perhitungan 1 atau konsep ringkas]\n"
                "- [Langkah perhitungan 2]\n"
                "- [Kesimpulan/Total akhir]\n"
                "PASTIKAN seluruh alur pembahasan ini digabungkan ke dalam SATU teks panjang di dalam field 'explanation' (PENTING: JANGAN menekan tombol enter/baris baru secara langsung! Gunakan teks literal \\n untuk memisahkan baris agar format JSON tetap valid)."
            )
        elif question_type == "TRUE_FALSE":
            instruction_text = (
                "Tulis pembahasan sangat singkat, padat, dan to the point. "
                "Jangan mengulang-ulang penjelasan rumus atau perhitungan yang sama pada setiap pernyataan. "
                "Susun pembahasan Anda menggunakan format berpoin:\n"
                "- **Pernyataan 1:** [BENAR/SALAH]. [Alasan maksimal 1 kalimat pendek].\n"
                "- **Pernyataan 2:** [BENAR/SALAH]. [Alasan maksimal 1 kalimat pendek].\n"
                "- [dan seterusnya...]\n"
                "PASTIKAN seluruh alur pembahasan ini digabungkan ke dalam SATU teks panjang di dalam field 'explanation' (PENTING: JANGAN menekan tombol enter/baris baru secara langsung! Gunakan teks literal \\n untuk memisahkan baris agar format JSON tetap valid)."
            )
        else:
            instruction_text = "Tulis pembahasan singkat. Sebutkan dengan jelas nomor/angka pilihan apa saja yang Anda simpulkan benar beserta alasannya."
            
    # Tentukan template JSON berdasarkan tingkat detail dan tipe soal
    if detail_level == "detailed":
        if question_type == "MULTIPLE_CHOICE":
            json_template = '{"explanation": "**Kunci Jawaban:** X\\n\\n**Konsep Dasar:**\\n...\\n\\n**Langkah Penyelesaian:**\\n...\\n\\n**Kesimpulan Singkat:**\\n...\\n\\n**Analisis Opsi Lain (Opsional):**\\n..."}'
        elif question_type == "TRUE_FALSE":
            json_template = '{"explanation": "**Konsep Dasar:**\\n...\\n\\n**Pembahasan Pernyataan:**\\n- **Pernyataan 1:** BENAR/SALAH. ...\\n- **Pernyataan 2:** BENAR/SALAH. ...\\n- **Pernyataan 3:** BENAR/SALAH. ..."}'
        else:
            json_template = '{"explanation": "**Kunci Jawaban:** 1 dan 3\\n\\n**Konsep Dasar:**\\n...\\n\\n**Analisis Pilihan Benar:**\\n- **Opsi X:** ...\\n- **Opsi Y:** ...\\n\\n**Analisis Pilihan Salah:**\\n- **Opsi Z:** ...\\n- **Opsi W:** ..."}'
    else:
        if question_type == "MULTIPLE_CHOICE":
            json_template = '{"explanation": "**Jawaban Benar:** X\\n\\n**Alasan Singkat:**\\n- ...\\n- ..."}'
        elif question_type == "TRUE_FALSE":
            json_template = '{"explanation": "- **Pernyataan 1:** BENAR/SALAH. ...\\n- **Pernyataan 2:** BENAR/SALAH. ...\\n- **Pernyataan 3:** BENAR/SALAH. ..."}'
        else:
            json_template = '{"explanation": "[Opsi benar adalah 1 dan 3 karena ...] \\n[Alasan singkat]"}'

    if question_type == "TRUE_FALSE":
        return f"""Anda adalah pemeriksa soal yang teliti{subject_part} untuk siswa kelas 6 SD. Berikut sebuah soal Benar-Salah majemuk beserta pernyataan-pernyataannya (TANPA diberi tahu mana yang benar/salah). Hitung/analisis sendiri dari awal untuk menentukan status Benar atau Salah dari setiap pernyataan, lalu tulis pembahasannya.

Soal: {question_text}
Pilihan:
{options_block}

{instruction_text}
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Evaluasi setiap pernyataan secara eksplisit (misalnya "Pernyataan 1 Benar karena...", "Pernyataan 2 Salah karena...").
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali (tanda $, \\frac, \\times, \\div, \\sqrt, ^, dan sejenisnya), karena teks ini ditampilkan APA ADANYA ke siswa. Tulis pecahan dan operasi hitung dalam teks biasa, misalnya "2 1/4", "3 x 4", "12 : 3", dan untuk pangkat pakai simbol seperti "5\u00b2" atau eja "5 pangkat 2".
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{json_template}"""

    elif question_type == "MULTIPLE_RESPONSE":
        return f"""Anda adalah pemeriksa soal yang teliti{subject_part} untuk siswa kelas 6 SD. Berikut sebuah soal Pilihan Ganda Kompleks beserta pilihan jawabannya (TANPA diberi tahu mana yang benar). Hitung/analisis sendiri dari awal untuk menentukan pilihan-pilihan mana saja yang benar (jawaban benar bisa lebih dari satu), lalu tulis pembahasannya.

Soal: {question_text}
Pilihan:
{options_block}

{instruction_text}
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Ingat, jawaban benar bisa LEBIH DARI SATU.
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali. Tulis pecahan dan operasi hitung dalam teks biasa.
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{json_template}"""

    return f"""Anda adalah pemeriksa soal yang teliti{subject_part} untuk siswa kelas 6 SD. Berikut sebuah soal pilihan ganda beserta pilihan jawabannya (TANPA diberi tahu mana yang benar). Hitung/analisis sendiri dari awal untuk menentukan SATU jawaban yang paling tepat, lalu tulis pembahasannya.

Soal: {question_text}
Pilihan:
{options_block}

{instruction_text}
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Sebutkan HANYA SATU huruf sebagai jawaban benar -- jangan ragu-ragu, jangan menyebut lebih dari satu kemungkinan.
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali (tanda $, \\frac, \\times, \\div, \\sqrt, ^, dan sejenisnya), karena teks ini ditampilkan APA ADANYA ke siswa. Tulis pecahan dan operasi hitung dalam teks biasa, misalnya "2 1/4", "3 x 4", "12 : 3", dan untuk pangkat pakai simbol seperti "5\u00b2" atau eja "5 pangkat 2".
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{json_template}"""


def _prepare_explanation_input(question_text, raw_options, *, require_answer=True, question_type="MULTIPLE_CHOICE"):
    """
    Memvalidasi & merapikan isi form dari frontend.

    require_answer=True (default -- dipakai /ai-verify-answer, yang
    membandingkan kesimpulan independen AI dengan kunci yang SUDAH
    ditandai guru di form): jawaban benar harus TEPAT SATU, sejalan
    dengan aturan penyimpanan soal. Mengembalikan (teks_soal,
    [(kode, teks), ...], kode_jawaban_benar), atau melempar
    HTTPException 400 dengan pesan yang jelas untuk guru.

    require_answer=False (dipakai /ai-explanation): status is_correct
    di form diabaikan sepenuhnya -- alurnya sekarang guru bisa
    membuat pembahasan DULU, baru menandai jawaban benar manual
    setelah membaca kesimpulan AI di teksnya. Mengembalikan
    (teks_soal, [(kode, teks), ...]) TANPA kode_jawaban_benar.
    """

    text = (question_text or "").strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Teks soal wajib diisi terlebih dahulu"
        )

    options = []
    correct_codes = []
    seen_codes = set()

    for raw in raw_options:
        code = (raw.option_code or "").strip().upper()
        option_text = (raw.option_text or "").strip()

        is_allowed_code = False
        if question_type == "TRUE_FALSE":
            is_allowed_code = code in ["1", "2", "3", "4", "5"]
        else:
            is_allowed_code = code in get_allowed_options(question_type)

        if not is_allowed_code or code in seen_codes or not option_text:
            continue

        seen_codes.add(code)
        options.append((code, option_text))

        if raw.is_correct:
            correct_codes.append(code)

    if len(options) < 2:
        raise HTTPException(
            status_code=400,
            detail="Isi minimal dua pilihan jawaban terlebih dahulu"
        )

    if not require_answer:
        return text, options

    if question_type == "MULTIPLE_CHOICE" and len(correct_codes) != 1:
        raise HTTPException(
            status_code=400,
            detail="Tandai tepat satu jawaban yang benar terlebih dahulu"
        )
    elif question_type == "MULTIPLE_RESPONSE" and len(correct_codes) < 1:
        raise HTTPException(
            status_code=400,
            detail="Tandai minimal satu jawaban yang benar terlebih dahulu"
        )

    # Untuk TRUE_FALSE dan MULTIPLE_RESPONSE kita kembalikan list of correct codes
    if question_type in ["TRUE_FALSE", "MULTIPLE_RESPONSE"]:
        return text, options, correct_codes
    return text, options, correct_codes[0]


def _clean_explanation_text(text: str) -> str:
    """
    Merapikan pembahasan dari AI: buang notasi LaTeX (fungsi yang
    sama dengan generate soal), sisa markdown, awalan "Pembahasan:",
    dan batasi panjangnya (dipotong di akhir kalimat kalau bisa).
    """

    cleaned = _clean_ai_math_notation(text.strip())

    cleaned = cleaned.replace("**", "").replace("`", "")

    cleaned = re.sub(
        r"^\s*pembahasan\s*:\s*", "", cleaned, flags=re.IGNORECASE
    )

    cleaned = re.sub(r"\n{2,}", "\n", cleaned).strip()

    if len(cleaned) > MAX_EXPLANATION_CHARS:
        cut = cleaned[:MAX_EXPLANATION_CHARS]

        last_sentence_end = max(
            cut.rfind("."), cut.rfind("!"), cut.rfind("?")
        )

        if last_sentence_end >= MAX_EXPLANATION_CHARS // 2:
            cut = cut[: last_sentence_end + 1]

        cleaned = cut.rstrip()

    return cleaned


def _build_verification_with_explanation_prompt(
    question_text: str,
    options: list[dict],
    question_type: str = "MULTIPLE_CHOICE",
) -> str:
    """
    Mirip _build_verification_prompt di atas (soal + pilihan, TANPA
    kunci jawaban, minta AI simpulkan sendiri) -- TAPI sekaligus
    minta pembahasannya juga dalam JSON yang sama, khusus dipakai
    _verify_explanation_answer/endpoint "Verifikasi Jawaban" di
    bawah. SENGAJA fungsi terpisah dari _build_verification_prompt
    (bukan menambah parameter opsional ke situ): yang lama dipakai
    juga oleh generate_question_ai() (Tahap 2) yang sengaja dibuat
    seringkas mungkin (bisa dipanggil berkali-kali/bulk), jadi jangan
    diperberat dengan permintaan pembahasan yang tidak dibutuhkan di
    sana.
    """

    options_text = "\n".join(
        f"{option['option_code']}. {option['option_text']}"
        for option in options
    )

    if question_type == "TRUE_FALSE":
        return f"""Anda adalah pemeriksa soal yang teliti untuk siswa kelas 6 SD. Berikut sebuah soal Benar-Salah majemuk beserta pernyataan-pernyataannya (TANPA diberi tahu mana yang benar/salah). Hitung/analisis sendiri dari awal, tentukan pernyataan mana saja yang berstatus Benar, lalu tulis pembahasannya.

Soal:
{question_text}

Pernyataan:
{options_text}

Tulis pembahasan singkat. Bahas satu per satu status (Benar/Salah) dari tiap pernyataan di atas beserta alasannya.
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Evaluasi setiap pernyataan secara eksplisit (misalnya "Pernyataan 1 Benar karena...", "Pernyataan 2 Salah karena...").
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali (tanda $, \\frac, \\times, \\div, \\sqrt, ^, dan sejenisnya), karena teks ini ditampilkan APA ADANYA ke siswa. Tulis pecahan dan operasi hitung dalam teks biasa, misalnya "2 1/4", "3 x 4", "12 : 3", dan untuk pangkat pakai simbol seperti "5\u00b2" atau eja "5 pangkat 2".
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{{"correct_option_codes": ["1", "3"], "explanation": "pembahasan di sini"}}"""

    elif question_type == "MULTIPLE_RESPONSE":
        return f"""Anda adalah pemeriksa soal yang teliti untuk siswa kelas 6 SD. Berikut sebuah soal Pilihan Ganda Kompleks beserta pilihan jawabannya (TANPA diberi tahu mana yang benar). Hitung/analisis sendiri dari awal, tentukan pilihan-pilihan mana saja yang benar (jawaban benar bisa lebih dari satu), lalu tulis pembahasannya.

Soal:
{question_text}

Pilihan:
{options_text}

Tulis pembahasan singkat. Sebutkan dengan jelas nomor/angka pilihan apa saja yang Anda simpulkan benar beserta alasannya.
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Ingat, jawaban benar bisa LEBIH DARI SATU.
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali. Tulis pecahan dan operasi hitung dalam teks biasa.
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{{"correct_option_codes": ["1", "3"], "explanation": "pembahasan di sini"}}"""

    return f"""Anda adalah pemeriksa soal yang teliti untuk siswa kelas 6 SD. Berikut sebuah soal pilihan ganda beserta pilihan jawabannya (TANPA diberi tahu mana yang benar). Hitung/analisis sendiri dari awal, tentukan SATU huruf pilihan yang paling benar, lalu tulis pembahasannya.

Soal:
{question_text}

Pilihan:
{options_text}

Tulis pembahasan singkat (2 sampai 4 kalimat). Kalimat PERTAMA harus menyebutkan dengan jelas opsi yang Anda simpulkan benar (misalnya "Jawaban yang benar adalah B karena ..."), lalu kalimat berikutnya menjelaskan alasannya.
Ketentuan:
- Gunakan bahasa Indonesia baku yang sederhana dan ramah anak SD.
- Sebutkan HANYA SATU huruf sebagai jawaban benar -- jangan ragu-ragu, jangan menyebut lebih dari satu kemungkinan.
- JANGAN menambahkan fakta di luar informasi soal, kecuali pengetahuan umum yang memang dibutuhkan untuk menjelaskan jawabannya.
- Notasi Matematika: JANGAN gunakan notasi LaTeX sama sekali (tanda $, \\frac, \\times, \\div, \\sqrt, ^, dan sejenisnya), karena teks ini ditampilkan APA ADANYA ke siswa. Tulis pecahan dan operasi hitung dalam teks biasa, misalnya "2 1/4", "3 x 4", "12 : 3", dan untuk pangkat pakai simbol seperti "5\u00b2" atau eja "5 pangkat 2".
Jawab HANYA dengan JSON valid, tanpa teks lain dan tanpa markdown, dengan format persis seperti ini:
{{"correct_option_code": "A", "explanation": "pembahasan di sini"}}"""


async def _verify_explanation_answer(
    db: Session,
    question_text: str,
    options: list[tuple[str, str]],
    question_type: str = "MULTIPLE_CHOICE",
    image_bytes: bytes | None = None,
    mime_type: str | None = None,
) -> tuple[str | list[str], str] | None:
    """
    Verifikasi independen (panggilan AI ekstra): panggil provider AI
    dengan prompt TERPISAH yang hanya berisi teks soal + pilihan
    (TANPA kunci jawaban), minta dihitung/disimpulkan ulang dari awal
    SEKALIGUS pembahasannya -- lihat
    _build_verification_with_explanation_prompt. Sengaja diminta
    sekaligus dalam SATU panggilan (bukan panggilan terpisah untuk
    kode lalu panggilan lain untuk pembahasan) supaya tombol
    "Verifikasi Jawaban" tetap 1 panggilan AI seperti sebelumnya,
    tidak nambah biaya -- pembahasannya "gratis" ikut kebawa, caller
    yang memutuskan mau dipakai atau dibuang (lihat verify_answer_ai
    di bawah: dibuang kalau kunci guru sudah cocok, dikirim ke
    frontend sebagai saran kalau ternyata beda).

    Dipakai OLEH TOMBOL TERPISAH "Verifikasi Jawaban" (lihat endpoint
    verify_answer_ai di bawah), dijalankan SETELAH guru menandai
    jawaban benar secara manual di form (lihat komentar di atas
    build_explanation_prompt soal alur "Pembahasan dengan AI" yang
    sekarang dibuat sebelum kunci jawaban ditandai). Ini panggilan AI
    ekstra (menambah waktu tunggu & biaya token) yang mengecek ulang
    dari nol apakah kunci yang baru saja ditandai guru itu sendiri
    masuk akal, jadi guru sendiri yang memutuskan kapan perlu
    menjalankannya lewat tombolnya -- bukan otomatis.

    Mengembalikan (kode_opsi, pembahasan) hasil kesimpulan independen
    AI, atau None kalau verifikasi gagal dijalankan (provider error/
    timeout/JSON tidak valid) atau AI tidak menjawab format yang
    diminta.
    """

    options_payload = [
        {"option_code": code, "option_text": text}
        for code, text in options
    ]

    verification_prompt = _build_verification_with_explanation_prompt(
        question_text, options_payload, question_type
    )

    try:

        if image_bytes:
            from ai_vision import call_active_vision_provider
            verification_result = await call_active_vision_provider(
                verification_prompt, image_bytes, mime_type, db
            )
        else:
            verification_result = await ai_providers.call_active_provider(
                verification_prompt, db
            )

        suggested_explanation = _clean_explanation_text(
            str(verification_result.get("explanation", ""))
        )

        if question_type in ["TRUE_FALSE", "MULTIPLE_RESPONSE"]:
            codes = verification_result.get("correct_option_codes", [])
            if not isinstance(codes, list):
                return None
            verified_code = [str(c).strip().upper() for c in codes]
            # Validasi codes
            for c in verified_code:
                if question_type == "TRUE_FALSE" and c not in ["1", "2", "3", "4", "5"]:
                    return None
                elif question_type == "MULTIPLE_RESPONSE" and c not in get_allowed_options(question_type):
                    return None
        else:
            verified_code = str(
                verification_result.get("correct_option_code", "")
            ).strip().upper()
            if verified_code not in get_allowed_options(question_type):
                return None

    except Exception:

        logger.warning(
            "Verifikasi independen jawaban (tombol \"Verifikasi "
            "Jawaban\") gagal dijalankan.",
            exc_info=True,
        )

        return None

    if not suggested_explanation:
        return None

    return verified_code, suggested_explanation


@router.post(
    "/ai-explanation",
    response_model=AIExplanationResponse
)
async def generate_explanation_ai(
    request_data: AIExplanationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    # require_answer=False: status is_correct di form (kalaupun ada)
    # sengaja diabaikan -- lihat komentar di atas build_explanation_prompt.
    question_text, options = _prepare_explanation_input(
        request_data.question_text,
        request_data.options,
        require_answer=False,
        question_type=request_data.question_type,
    )

    # Nama mapel hanya konteks tambahan di prompt; kalau tidak ada /
    # tidak ketemu, prompt tetap disusun tanpa nama mapel.
    subject_name = None

    if request_data.subject_id:
        subject = (
            db.query(Subject)
            .filter(Subject.id == request_data.subject_id)
            .first()
        )

        if subject:
            subject_name = subject.name

    prompt = build_explanation_prompt(
        subject_name,
        question_text,
        options,
        request_data.question_type,
        request_data.detail_level,
    )

    image_bytes = None
    mime_type = None

    if request_data.question_id:
        question = (
            db.query(Question)
            .filter(Question.id == request_data.question_id)
            .first()
        )
        if question:
            ensure_same_org_or_super_admin(current_user, question)
        if question and question.has_image and question.image_data:
            image_bytes = question.image_data
            mime_type = question.image_mime_type or "image/png"

    if image_bytes:
        from ai_vision import call_active_vision_provider
        ai_result = await call_active_vision_provider(
            prompt, image_bytes, mime_type, db
        )
    else:
        larger_output = (request_data.detail_level == "detailed")
        ai_result = await ai_providers.call_active_provider(prompt, db, larger_output)

    raw_explanation = ""

    if isinstance(ai_result, dict):
        parts = []
        if "explanation" in ai_result and isinstance(ai_result["explanation"], str):
            parts.append(ai_result.pop("explanation"))
        elif "pembahasan" in ai_result and isinstance(ai_result["pembahasan"], str):
            parts.append(ai_result.pop("pembahasan"))
            
        for key, value in ai_result.items():
            if isinstance(value, str):
                parts.append(f"{value}")
                
        raw_explanation = "\n".join(parts)

    explanation = _clean_explanation_text(str(raw_explanation))

    if not explanation:
        raise HTTPException(
            status_code=502,
            detail="AI tidak menghasilkan pembahasan. Coba lagi."
        )

    return AIExplanationResponse(explanation=explanation)


# =========================================================
# VERIFIKASI JAWABAN DENGAN AI (tombol TERPISAH & OPSIONAL,
# "Verifikasi Jawaban", bukan bagian dari "Pembahasan dengan AI")
#
# Guru yang sudah menandai jawaban benar (biasanya setelah membaca
# pembahasan dari tombol "Pembahasan dengan AI" dan mengklik manual)
# bisa minta AI menghitung ulang soal dari nol -- TANPA diberi tahu
# kunci jawabannya -- untuk mengecek independen apakah kunci yang
# ditandai di form itu sendiri masuk akal. Beda dari "Pembahasan
# dengan AI": endpoint itu SEKARANG JUGA tidak diberi tahu kuncinya
# (lihat komentar di atas build_explanation_prompt), tapi tujuannya
# beda -- endpoint itu untuk membuat draf pembahasan, endpoint ini
# khusus untuk mengecek ulang kunci yang SUDAH ditandai guru di form.
#
# Sengaja jadi tombol terpisah (bukan otomatis nempel di setiap
# klik "Pembahasan dengan AI"): ini panggilan AI ekstra (menambah
# waktu tunggu & biaya token), jadi guru yang menentukan kapan perlu
# menjalankannya -- bukan dipaksa setiap kali.
# =========================================================

@router.post(
    "/ai-verify-answer",
    response_model=AIVerifyAnswerResponse
)
async def verify_answer_ai(
    request_data: AIVerifyAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    question_text, options, correct_code = _prepare_explanation_input(
        request_data.question_text,
        request_data.options,
        question_type=request_data.question_type,
    )

    image_bytes = None
    mime_type = None

    if request_data.question_id:
        question = (
            db.query(Question)
            .filter(Question.id == request_data.question_id)
            .first()
        )
        if question:
            ensure_same_org_or_super_admin(current_user, question)
        if question and question.has_image and question.image_data:
            image_bytes = question.image_data
            mime_type = question.image_mime_type or "image/png"

    verification_result = await _verify_explanation_answer(
        db, question_text, options, request_data.question_type, image_bytes, mime_type
    )

    if verification_result is None:
        return AIVerifyAnswerResponse(
            checked=False,
            verified_option_code=None,
            matches=None,
            message=(
                "Verifikasi tidak bisa dijalankan saat ini (provider "
                "AI error/timeout, atau jawabannya tidak valid). Coba "
                "lagi sebentar lagi."
            ),
            suggested_explanation=None,
        )

    verified_code, suggested_explanation = verification_result

    if request_data.question_type in ["TRUE_FALSE", "MULTIPLE_RESPONSE"]:
        matches = set(verified_code) == set(correct_code)
        display_verified_code = ", ".join(sorted(verified_code))
        display_correct_code = ", ".join(sorted(correct_code))
    else:
        matches = verified_code == correct_code
        display_verified_code = verified_code
        display_correct_code = correct_code

    if matches:
        message = (
            "Pengecekan ulang independen oleh AI (tanpa diberi tahu "
            f"kunci jawaban) juga menyimpulkan opsi {display_correct_code} -- "
            "sejalan dengan kunci yang ditandai di form."
        )

        # Pembahasan hasil AI dibuang -- guru tidak butuh, kunci yang
        # ada sudah sejalan dengan kesimpulan independen AI.
        return AIVerifyAnswerResponse(
            checked=True,
            verified_option_code=display_verified_code,
            matches=True,
            message=message,
            suggested_explanation=None,
        )

    message = (
        "Pengecekan ulang independen oleh AI (tanpa diberi tahu "
        f"kunci jawaban) menghasilkan opsi {display_verified_code}, "
        f"berbeda dari kunci yang ditandai di form ({display_correct_code}"
        "). Ini bisa berarti kunci jawabannya keliru -- periksa "
        "kembali sebelum menyimpan."
    )

    return AIVerifyAnswerResponse(
        checked=True,
        verified_option_code=display_verified_code,
        matches=False,
        message=message,
        # Dikirim HANYA saat mismatch -- pembahasan versi AI untuk
        # opsi verified_code, siap ditawarkan ke guru sebagai
        # pengganti isi kolom Pembahasan lewat tombol "Gunakan
        # pembahasan ini" di ExplanationField.jsx. Guru tetap perlu
        # mencentang manual opsi verified_code -- endpoint/komponen
        # ini tidak mengubah status is_correct di form.
        suggested_explanation=suggested_explanation,
    )


# =========================================================
# IMPOR SOAL DARI DOKUMEN (PDF/DOCX/TXT)
#
# BEDA dari generate_question_ai() di atas: di sini AI TIDAK
# diminta membuat soal baru, hanya membaca ulang teks yang
# diupload guru dan menstrukturkannya. Dipecah jadi beberapa
# chunk (lihat document_parser.py) supaya dokumen berisi banyak
# soal tidak melebihi batas konteks provider AI (terutama Ollama
# lokal, num_ctx-nya kecil) dalam satu panggilan.
#
# Pendekatan di sini SENGAJA lebih longgar (lenient) dibanding
# generate_question_ai(): kalau satu soal hasil ekstraksi kurang
# lengkap (mis. opsi jawaban kurang dari 5, atau jawaban benar
# tidak terdeteksi jelas dari dokumen aslinya), soal itu TETAP
# dikembalikan dengan field `warning` terisi — bukan langsung
# ditolak — karena kualitas dokumen sumber sepenuhnya di luar
# kendali sistem. Guru tetap memeriksa/melengkapi tiap soal di
# layar review sebelum benar-benar disimpan lewat endpoint
# POST /api/questions biasa (yang validasinya tetap ketat).
# =========================================================

def _get_active_subject_or_404(db: Session, subject_id: int) -> Subject:
    """
    Dipakai KEDUA endpoint baru di bawah (prepare & process-chunk)
    supaya validasi mata pelajaran konsisten di keduanya —
    process_document_chunk() tidak bisa mengandalkan hasil validasi
    dari prepare_document_extraction() karena keduanya request
    HTTP terpisah (stateless), jadi validasinya perlu diulang.
    """

    subject = (
        db.query(Subject)
        .filter(
            Subject.id == subject_id
        )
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

    return subject


def build_document_extract_prompt(subject_name: str, chunk_text: str, question_type: str = "MULTIPLE_CHOICE") -> str:
    """
    Impor Soal dari Dokumen SEKARANG MURNI menyalin teks soal +
    pilihan jawaban -- TIDAK diminta mendeteksi/menandai jawaban
    benar (is_correct) ATAUPUN menyalin pembahasan (explanation) sama
    sekali, untuk SEMUA provider (bukan cuma Ollama seperti
    sebelumnya). Dua alasan sekaligus:

    1. Mendeteksi kunci jawaban dari format dokumen yang bervariasi
       (tebal, garis bawah, "Jawaban: C", tabel kunci terpisah, dst)
       rawan salah baca oleh AI -- dan kunci jawaban yang salah tapi
       tampak "sudah ditandai otomatis" lebih berbahaya daripada
       kosong sama sekali (guru bisa lengah tidak ngecek ulang kalau
       mengira itu sudah benar). Sekarang guru WAJIB menandai jawaban
       benar manual untuk SEMUA soal hasil impor -- lihat
       _normalize_extracted_options yang selalu is_correct=False.
    2. Output JSON per chunk jadi lebih ringkas (dulu ini juga alasan
       include_explanation=False khusus Ollama) -- lebih kecil jatah
       token yang dibutuhkan, lebih kecil peluang JSON kepotong &
       seluruh chunk terbuang, berlaku untuk provider apa pun.

    Pembahasan tetap bisa diisi belakangan lewat tombol "Pembahasan
    dengan AI" per soal di form Tambah/Edit Soal (yang sekarang
    independen -- lihat build_explanation_prompt).
    """

    curriculum_instruction = curriculum_catalog.format_curriculum_instruction(subject_name)

    if question_type == "TRUE_FALSE":
        return f"""Anda sedang membantu seorang guru mata pelajaran {subject_name} memindahkan soal-soal BENAR-SALAH MAJEMUK (Pilihan Ganda Kompleks) yang SUDAH ADA di sebuah dokumen lama ke sistem baru.

PENTING: Anda TIDAK membuat soal baru. Tugas Anda HANYA membaca teks di bawah ini dan menyalin ulang setiap soal Benar-Salah yang benar-benar ADA di dalamnya, apa adanya, ke dalam format JSON. Jangan mengarang, mengubah, atau menambah isi soal/pernyataan.

Teks dokumen (satu potongan, mungkin berisi beberapa soal):
---
{chunk_text}
---

Untuk SETIAP soal Benar-Salah yang Anda temukan di teks di atas (bisa 0 kalau memang tidak ada soal valid di potongan ini):
- Salin teks soal/stimulusnya persis seperti di dokumen ke "question_text".
- Salin SEMUA pernyataan yang ada (antara 2 hingga 5 pernyataan) ke "options", masing-masing dengan "option_code" (angka berurutan 1, 2, 3, dst) dan "option_text" (isi pernyataan).
- Untuk soal dengan pilihan/kategori benar/salah (mis. "Sesuai / Tidak Sesuai", "Fakta / Opini"), salin label positifnya ke "true_label" (mis. "Sesuai") dan label negatifnya ke "false_label" (mis. "Tidak Sesuai"). Jika tidak disebutkan eksplisit di soal, isi dengan "Benar" dan "Salah".
- JANGAN menandai atau menebak pernyataan mana yang benar atau salah, walaupun dokumen mencantumkannya -- itu akan ditentukan guru secara manual setelah diimpor.
- JANGAN sertakan pembahasan/penjelasan apa pun.
- {curriculum_instruction}

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, format persis seperti ini:
{{
  "questions": [
    {{
      "question_text": "...",
      "materi": "...",
      "sub_materi": "...",
      "fase": "Fase C",
      "kelas": "Kelas 6",
      "true_label": "Benar",
      "false_label": "Salah",
      "options": [
        {{"option_code": "1", "option_text": "..."}}
      ]
    }}
  ]
}}"""

    elif question_type == "MULTIPLE_RESPONSE":
        return f"""Anda sedang membantu seorang guru mata pelajaran {subject_name} memindahkan soal-soal PILIHAN GANDA KOMPLEKS (jawaban benar bisa lebih dari satu) yang SUDAH ADA di sebuah dokumen lama ke sistem baru.

PENTING: Anda TIDAK membuat soal baru. Tugas Anda HANYA membaca teks di bawah ini dan menyalin ulang setiap soal yang benar-benar ADA di dalamnya, apa adanya, ke dalam format JSON. Jangan mengarang, mengubah, atau menambah isi soal.

Teks dokumen (satu potongan, mungkin berisi beberapa soal):
---
{chunk_text}
---

Untuk SETIAP soal Pilihan Ganda Kompleks yang Anda temukan di teks di atas (bisa 0 kalau memang tidak ada soal valid di potongan ini):
- Salin teks soalnya persis seperti di dokumen ke "question_text".
- Salin SETIAP opsi/pilihan jawabannya ke dalam array "options", masing-masing dengan "option_code" (1, 2, 3, 4) dan "option_text" (isi pilihannya). Jika dokumen aslinya memakai A/B/C/D, ubahlah menjadi 1/2/3/4 secara berurutan.
- Walaupun ini soal pilihan ganda kompleks, JANGAN menandai atau menebak opsi mana yang benar, biarkan guru yang menandainya nanti.
- JANGAN sertakan pembahasan/penjelasan apa pun.
- {curriculum_instruction}

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, format persis seperti ini:
{{
  "questions": [
    {{
      "question_text": "...",
      "materi": "...",
      "sub_materi": "...",
      "fase": "Fase C",
      "kelas": "Kelas 6",
      "options": [
        {{
          "option_code": "1",
          "option_text": "..."
        }},
        {{
          "option_code": "2",
          "option_text": "..."
        }}
      ]
    }}
  ]
}}"""

    # MULTIPLE_CHOICE
    return f"""Anda sedang membantu seorang guru mata pelajaran {subject_name} memindahkan soal-soal PILIHAN GANDA yang SUDAH ADA di sebuah dokumen lama ke sistem baru.

PENTING: Anda TIDAK membuat soal baru. Tugas Anda HANYA membaca teks di bawah ini dan menyalin ulang setiap soal pilihan ganda yang benar-benar ADA di dalamnya, apa adanya, ke dalam format JSON. Jangan mengarang, mengubah, atau menambah isi soal/opsi.

Teks dokumen (satu potongan, mungkin berisi beberapa soal):
---
{chunk_text}
---

Untuk SETIAP soal pilihan ganda yang Anda temukan di teks di atas (bisa 0 kalau memang tidak ada soal valid di potongan ini):
- Salin teks soalnya persis seperti di dokumen ke "question_text".
- Salin SEMUA pilihan jawaban yang ada (boleh kurang dari 4 kalau memang begitu di dokumen aslinya) ke "options", masing-masing dengan "option_code" (huruf sesuai dokumen, atau A/B/C/D berurutan kalau dokumen tidak memberi huruf) dan "option_text".
- JANGAN menandai atau menebak jawaban mana yang benar, walaupun dokumen mencantumkan kunci jawabannya -- itu akan ditentukan guru secara manual setelah diimpor.
- JANGAN sertakan pembahasan/penjelasan apa pun.
- {curriculum_instruction}

Jawab HANYA dengan JSON valid, tanpa teks lain, tanpa markdown, format persis seperti ini:
{{
  "questions": [
    {{
      "question_text": "...",
      "materi": "...",
      "sub_materi": "...",
      "fase": "Fase C",
      "kelas": "Kelas 6",
      "options": [
        {{"option_code": "A", "option_text": "..."}}
      ]
    }}
  ]
}}"""


def _normalize_extracted_options(
    raw_options,
    question_type: str = "MULTIPLE_CHOICE",
) -> tuple[list[dict], str | None]:
    """
    Versi LONGGAR dari validasi opsi di generate_question_ai(): tidak
    pernah melempar exception, selalu mengembalikan tepat
    len(ALLOWED_OPTIONS) slot opsi A-D (dilengkapi placeholder kosong
    kalau dokumen sumber kurang dari itu) beserta pesan `warning`
    kalau ada yang perlu diperiksa manual oleh guru.

    is_correct SELALU False di sini -- lihat docstring
    build_document_extract_prompt soal alasannya (AI sekarang tidak
    pernah diminta mendeteksi jawaban benar sama sekali, untuk SEMUA
    provider). Guru WAJIB menandai jawaban benar manual untuk semua
    soal hasil impor.
    """

    warnings: list[str] = []
    options_by_code: dict[str, dict] = {}
    leftover_texts: list[str] = []
    
    allowed_codes = get_allowed_options(question_type)

    if isinstance(raw_options, list):
        for raw_option in raw_options:
            if not isinstance(raw_option, dict):
                continue
            code = str(raw_option.get("option_code", "")).strip().upper()
            text = _clean_ai_math_notation(str(raw_option.get("option_text", "")).strip())
            
            if not text:
                continue

            if code not in allowed_codes or code in options_by_code:
                leftover_texts.append(text)
                continue

            options_by_code[code] = {
                "option_code": code,
                "option_text": text,
                "is_correct": bool(raw_option.get("is_correct", False)),
            }

    used_leftover = False

    # Pad with empty options if missing
    for code in allowed_codes:
        if code in options_by_code or not leftover_texts:
            continue
        options_by_code[code] = {
            "option_code": code,
            "option_text": leftover_texts.pop(0),
            "is_correct": False,
        }
        used_leftover = True

    if used_leftover:
        warnings.append(
            "Sebagian pilihan/pernyataan labelnya tidak terbaca sesuai format oleh AI, "
            "jadi urutannya diisi otomatis -- cek ulang urutannya sesuai dokumen aslinya."
        )

    if leftover_texts:
        warnings.append(
            f"Ditemukan {len(leftover_texts)} pilihan/pernyataan tambahan "
            f"di dokumen yang tidak ikut diimpor karena sistem hanya mendukung maksimal {len(allowed_codes)} pilihan."
        )

    if question_type in ("MULTIPLE_CHOICE", "MULTIPLE_RESPONSE"):
        missing_codes = [code for code in allowed_codes if code not in options_by_code]
        if missing_codes:
            warnings.append(
                "Pilihan " + ", ".join(missing_codes) + " tidak ditemukan di dokumen, lengkapi manual."
            )
        
        ordered_options = [
            options_by_code.get(
                code,
                {"option_code": code, "option_text": "", "is_correct": False},
            )
            for code in allowed_codes
        ]
    else:
        # TRUE_FALSE logic: only return the codes that were actually populated,
        # but ensure there are at least 2 options.
        ordered_options = []
        for code in allowed_codes:
            if code in options_by_code:
                ordered_options.append(options_by_code[code])
        
        # Ensure at least 2 options for TRUE_FALSE
        while len(ordered_options) < 2:
            next_code = str(len(ordered_options) + 1)
            ordered_options.append({"option_code": next_code, "option_text": "", "is_correct": False})
            warnings.append(f"Pernyataan {next_code} ditambahkan otomatis karena soal B-S harus memiliki minimal 2 pernyataan.")

    warning_text = " ".join(warnings) if warnings else None
    return ordered_options, warning_text


@router.post(
    "/ai-extract-document/prepare",
    response_model=AIDocumentPrepareResponse
)
async def prepare_document_extraction(
    subject_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):
    """
    LANGKAH 1 dari 2 (lihat process_document_chunk di bawah untuk
    langkah 2). Endpoint ini HANYA membaca file & memecahnya jadi
    beberapa potongan teks — TIDAK memanggil AI sama sekali, jadi
    cepat dan tidak berisiko timeout. Guru upload file SEKALI di
    sini, lalu frontend memproses tiap potongan teks yang
    dikembalikan satu-per-satu lewat /ai-extract-document/process-chunk
    (JSON biasa, bukan upload file lagi).

    Dipecah jadi 2 endpoint (bukan 1 seperti sebelumnya) supaya
    kalau AI gagal/lambat di tengah proses, hasil dari potongan
    yang SUDAH selesai tidak ikut hilang — masing-masing potongan
    adalah request terpisah, hasilnya langsung diterima frontend
    begitu selesai.
    """

    subject = _get_active_subject_or_404(db, subject_id)

    raw_text = await document_parser.extract_text_from_upload(file)

    blocks = document_parser.split_into_question_blocks(raw_text)

    # Ukuran chunk MENYESUAIKAN provider AI yang sedang aktif (kecil
    # untuk Ollama lokal, besar untuk Gemini cloud) — lihat
    # ai_providers.get_extract_chunk_chars() untuk alasannya.
    chunk_chars = ai_providers.get_extract_chunk_chars(db)

    block_groups = document_parser.chunk_blocks(
        blocks, max_chars_per_chunk=chunk_chars
    )

    chunks = [
        AIDocumentChunk(
            chunk_text="\n\n".join(group),
            expected_count=len(group),
        )
        for group in block_groups
    ]

    return AIDocumentPrepareResponse(
        subject_id=subject.id,
        subject_name=subject.name,
        chunks=chunks,
    )


@router.post(
    "/ai-extract-document/process-chunk",
    response_model=AIChunkProcessResponse
)
async def process_document_chunk(
    payload: AIChunkProcessRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):
    """
    LANGKAH 2 dari 2. Memproses SATU potongan teks (hasil langkah 1
    di atas) lewat AI, mengembalikan soal-soal yang berhasil
    dikenali dari potongan itu saja. Stateless — endpoint ini tidak
    menyimpan progres apa pun di server, frontend yang bertanggung
    jawab memanggil endpoint ini berulang kali untuk tiap potongan
    dan menggabungkan hasilnya di layar.

    Endpoint ini sendiri TIDAK menyimpan soal ke database — sama
    seperti sebelumnya, guru tetap memeriksa & menekan simpan lewat
    POST /api/questions per soal di layar review.
    """

    subject = _get_active_subject_or_404(db, payload.subject_id)

    prompt = build_document_extract_prompt(
        subject_name=subject.name,
        chunk_text=payload.chunk_text,
        question_type=payload.question_type,
    )

    try:

        # larger_output=True: satu chunk di sini bisa berisi
        # BEBERAPA soal sekaligus, beda dari generate_question_ai
        # yang outputnya selalu 1 soal — lihat penjelasan di
        # ai_providers.call_ollama_provider/call_gemini_provider.
        ai_result = await ai_providers.call_active_provider(
            prompt, db, larger_output=True
        )

        raw_questions = ai_result.get("questions", [])

        if not isinstance(raw_questions, list):
            raise ValueError("'questions' bukan berupa list")

    except ai_providers.AIJsonParseError:

        # BEDA dari except HTTPException di bawah: kegagalan JSON
        # ini soal KUALITAS satu kali generate (model AI kadang
        # menghasilkan JSON kepotong/aneh secara acak — lihat
        # docstring AIJsonParseError di ai_providers.py), BUKAN
        # masalah konfigurasi yang pasti terus gagal. Coba SEKALI
        # LAGI dulu sebelum menyerah — sebelumnya kegagalan macam
        # ini langsung membatalkan SELURUH proses impor (ikut masuk
        # ke except HTTPException di bawah), padahal kalau dokumennya
        # cuma 1 potongan (seperti yang dialami Akmal), itu berarti
        # HASILNYA NIHIL SAMA SEKALI walau cuma satu kali generate
        # yang kebetulan gagal.
        logger.warning(
            "Hasil AI bukan JSON valid untuk satu potongan dokumen, "
            "mencoba ulang sekali sebelum melewati potongan ini.",
        )

        try:

            ai_result = await ai_providers.call_active_provider(
                prompt, db, larger_output=True
            )

            raw_questions = ai_result.get("questions", [])

            if not isinstance(raw_questions, list):
                raise ValueError("'questions' bukan berupa list")

        except Exception:

            # Percobaan ulang JUGA gagal — lewati potongan ini saja
            # (SAMA seperti except Exception generik di bawah),
            # BUKAN menghentikan potongan lain yang belum diproses.
            logger.warning(
                "Percobaan ulang untuk potongan dokumen ini juga "
                "gagal, potongan ini dilewati.",
                exc_info=True,
            )

            return AIChunkProcessResponse(
                questions=[],
                skipped_count=payload.expected_count,
            )

    except HTTPException:

        # Provider AI melempar error eksplisit (mis. Ollama tidak
        # jalan, Gemini API key salah) — ini masalah konfigurasi,
        # bukan sekadar satu potongan dokumen yang sulit
        # di-parsing, jadi diteruskan apa adanya supaya guru tahu
        # akar masalahnya alih-alih melihat hasil kosong yang
        # membingungkan. Frontend berhenti memproses chunk
        # berikutnya kalau ini terjadi (lihat QuestionManagement.jsx)
        # karena kemungkinan besar chunk lain juga akan gagal
        # dengan alasan yang sama.
        raise

    except Exception:

        logger.warning(
            "Gagal mem-parsing hasil AI untuk satu potongan "
            "dokumen, potongan ini dilewati.",
            exc_info=True,
        )

        return AIChunkProcessResponse(
            questions=[],
            skipped_count=payload.expected_count,
        )

    extracted_questions: list[AIExtractedQuestion] = []

    produced_count = 0

    for raw_question in raw_questions:

        if not isinstance(raw_question, dict):
            continue

        question_text = _clean_ai_math_notation(
            str(raw_question.get("question_text", "")).strip()
        )

        if not question_text:
            continue

        options, options_warning = _normalize_extracted_options(
            raw_question.get("options", []),
            question_type=payload.question_type,
        )

        explanation = _clean_ai_math_notation(
            str(raw_question.get("explanation", "")).strip()
        ) or None

        tags = curriculum_catalog.normalize_curriculum_tags(
            subject.name,
            raw_question.get("materi"),
            raw_question.get("sub_materi"),
            raw_question.get("fase"),
            raw_question.get("kelas"),
        )

        extracted_questions.append(
            AIExtractedQuestion(
                question_text=question_text,
                question_type=payload.question_type,
                difficulty="MEDIUM",
                explanation=explanation,
                materi=tags["materi"],
                sub_materi=tags["sub_materi"],
                fase=tags["fase"],
                kelas=tags["kelas"],
                points=1,
                options=options,
                warning=options_warning,
            )
        )

        produced_count += 1

    # Perkiraan kasar: kalau AI menghasilkan soal lebih sedikit dari
    # jumlah blok yang "dijanjikan" chunk ini (expected_count, dari
    # langkah 1), anggap sisanya gagal terdeteksi (mis. blok itu
    # ternyata bukan soal PG, atau AI melewatkannya). Bukan angka
    # pasti, tapi cukup untuk memberi sinyal ke guru bahwa ada
    # bagian dokumen yang perlu dicek manual.
    skipped_count = max(0, payload.expected_count - produced_count)

    return AIChunkProcessResponse(
        questions=extracted_questions,
        skipped_count=skipped_count,
    )


# =========================================================
# CREATE QUESTION
# =========================================================

@router.post(
    "",
    response_model=QuestionResponse
)
def create_question(
    question_data: QuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    validate_question_data(question_data)

    subject = (
        db.query(Subject)
        .filter(
            Subject.id == question_data.subject_id
        )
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

    tags = curriculum_catalog.normalize_curriculum_tags(
        subject.name,
        question_data.materi,
        question_data.sub_materi,
        question_data.fase,
        question_data.kelas,
    )

    source_val = (getattr(question_data, "source", None) or "MANUAL").strip().upper()
    if source_val not in ALLOWED_SOURCES:
        source_val = "MANUAL"

    org_id = resolve_write_org_id(current_user)
    q_code = normalize_question_code(getattr(question_data, "question_code", None))
    if q_code:
        ensure_unique_question_code(db, org_id, q_code)
    else:
        q_code = generate_next_question_code(db, question_data.subject_id, org_id)

    question = Question(
        subject_id=question_data.subject_id,
        question_code=q_code,
        stimulus_text=(
            question_data.stimulus_text.strip()
            if question_data.stimulus_text and question_data.stimulus_text.strip()
            else None
        ),
        question_text=question_data.question_text.strip(),
        image_position=(
            question_data.image_position
            if question_data.image_position in ("AFTER_STIMULUS", "AFTER_QUESTION")
            else "AFTER_STIMULUS"
        ),
        question_type=question_data.question_type,
        difficulty=question_data.difficulty,
        explanation=question_data.explanation,
        materi=tags["materi"],
        sub_materi=tags["sub_materi"],
        fase=tags["fase"],
        kelas=tags["kelas"],
        points=question_data.points,
        true_label=getattr(question_data, "true_label", None),
        false_label=getattr(question_data, "false_label", None),
        is_active=question_data.is_active,
        source=source_val,
        created_by=current_user.id,
        organization_id=org_id,
        visibility="ORG",
    )

    db.add(question)
    db.flush()

    for option_data in question_data.options:

        option = QuestionOption(
            question_id=question.id,
            option_code=
                option_data.option_code.strip().upper(),
            option_text=
                option_data.option_text.strip(),
            is_correct=
                option_data.is_correct
        )

        db.add(option)

    db.commit()
    db.refresh(question)

    question.options = (
        db.query(QuestionOption)
        .filter(
            QuestionOption.question_id ==
            question.id
        )
        .order_by(
            QuestionOption.option_code
        )
        .all()
    )

    return question


# =========================================================
# UPDATE QUESTION
# =========================================================

@router.put(
    "/{question_id}",
    response_model=QuestionResponse
)
def update_question(
    question_id: int,
    question_data: QuestionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    validate_question_data(question_data)

    question = (
        db.query(Question)
        .filter(
            Question.id == question_id
        )
        .with_for_update()
        .first()
    )

    if not question:

        raise HTTPException(
            status_code=404,
            detail="Soal tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, question)
    if not can_manage_content(current_user, question):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin mengubah soal ini")

    _ensure_safe_question_edit(db, question, question_data)

    subject = (
        db.query(Subject)
        .filter(
            Subject.id == question_data.subject_id
        )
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
    # Cegah menonaktifkan soal yang masih dipakai di tryout
    # -----------------------------------------------------

    if question.is_active and not question_data.is_active:

        tryout_titles = get_tryout_titles_using_question(
            db, question.id
        )

        if tryout_titles:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Soal ini tidak dapat dinonaktifkan karena masih "
                    "digunakan pada tryout: "
                    + ", ".join(f'"{title}"' for title in tryout_titles)
                    + ". Hapus soal ini dari tryout tersebut terlebih dahulu."
                )
            )

    if getattr(question_data, "question_code", None) is not None:
        q_code = normalize_question_code(question_data.question_code)
        if q_code:
            ensure_unique_question_code(
                db,
                question.organization_id,
                q_code,
                exclude_question_id=question.id,
            )
            question.question_code = q_code
        elif not question.question_code:
            question.question_code = generate_next_question_code(
                db, question_data.subject_id, question.organization_id
            )

    question.subject_id = (
        question_data.subject_id
    )

    question.stimulus_text = (
        question_data.stimulus_text.strip()
        if question_data.stimulus_text and question_data.stimulus_text.strip()
        else None
    )

    question.question_text = (
        question_data.question_text.strip()
    )

    question.image_position = (
        question_data.image_position
        if question_data.image_position in ("AFTER_STIMULUS", "AFTER_QUESTION")
        else "AFTER_STIMULUS"
    )

    question.question_type = (
        question_data.question_type
    )

    question.difficulty = (
        question_data.difficulty
    )

    question.explanation = (
        question_data.explanation
    )

    if any(
        val is not None
        for val in (
            question_data.materi,
            question_data.sub_materi,
            question_data.fase,
            question_data.kelas,
        )
    ):
        tags = curriculum_catalog.normalize_curriculum_tags(
            subject.name,
            question_data.materi,
            question_data.sub_materi,
            question_data.fase,
            question_data.kelas,
        )
        question.materi = tags["materi"]
        question.sub_materi = tags["sub_materi"]
        question.fase = tags["fase"]
        question.kelas = tags["kelas"]

    question.points = (
        question_data.points
    )

    if hasattr(question_data, "true_label"):
        question.true_label = question_data.true_label
    
    if hasattr(question_data, "false_label"):
        question.false_label = question_data.false_label

    question.is_active = (
        question_data.is_active
    )

    # Hapus pilihan lama
    db.query(QuestionOption).filter(
        QuestionOption.question_id ==
        question.id
    ).delete(
        synchronize_session=False
    )

    # Masukkan pilihan baru
    for option_data in question_data.options:

        option = QuestionOption(
            question_id=question.id,
            option_code=
                option_data.option_code.strip().upper(),
            option_text=
                option_data.option_text.strip(),
            is_correct=
                option_data.is_correct
        )

        db.add(option)

    db.commit()
    db.refresh(question)

    question.options = (
        db.query(QuestionOption)
        .filter(
            QuestionOption.question_id ==
            question.id
        )
        .order_by(
            QuestionOption.option_code
        )
        .all()
    )

    return question


# =========================================================
# DELETE QUESTION
# =========================================================

@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    question = (
        db.query(Question)
        .filter(
            Question.id == question_id
        )
        .with_for_update()
        .first()
    )

    if not question:

        raise HTTPException(
            status_code=404,
            detail="Soal tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, question)
    if not can_manage_content(current_user, question):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin menghapus soal ini")

    # -----------------------------------------------------
    # Hak hapus:
    #   ADMIN -> boleh menghapus semua soal.
    #   GURU  -> hanya soal yang DIA BUAT SENDIRI (created_by ==
    #            id user yang login). Soal tanpa pencatat pembuat
    #            (created_by NULL, mis. data lama) hanya bisa
    #            dihapus ADMIN.
    # Pesannya SENGAJA berbeda dari "Tidak memiliki hak akses"
    # (role salah) supaya guru tahu penyebab sebenarnya.
    # Aturan yang sama dipakai frontend untuk menampilkan tombol
    # hapus (QuestionManagement.jsx -> canDeleteQuestion).
    # -----------------------------------------------------

    if (
        current_user.role == Role.GURU
        and question.created_by != current_user.id
    ):

        raise HTTPException(
            status_code=403,
            detail="Anda hanya dapat menghapus soal yang Anda buat sendiri."
        )

    # -----------------------------------------------------
    # Cegah menghapus soal yang sudah pernah dijawab siswa
    # (Tryout maupun Latihan)
    # -----------------------------------------------------
    answer_count = (
        db.query(Answer)
        .filter(Answer.question_id == question.id)
        .count()
    )
    practice_answer_count = (
        db.query(PracticeAnswer)
        .filter(PracticeAnswer.question_id == question.id)
        .count()
    )
    if answer_count > 0 or practice_answer_count > 0:
        raise HTTPException(
            status_code=400,
            detail=(
                "Soal ini tidak dapat dihapus karena sudah pernah "
                f"dijawab siswa ({answer_count + practice_answer_count} jawaban tercatat). "
                "Nonaktifkan soal ini saja alih-alih menghapusnya."
            ),
        )

    # -----------------------------------------------------
    # Cegah menghapus soal yang masih dipakai di latihan terbit
    # (soal yang hanya menempel di latihan DRAFT boleh dilepas otomatis)
    # -----------------------------------------------------
    published_practice = (
        db.query(Practice.title)
        .join(PracticeQuestion, PracticeQuestion.practice_id == Practice.id)
        .filter(
            PracticeQuestion.question_id == question.id,
            Practice.status == "PUBLISHED",
        )
        .first()
    )
    if published_practice:
        raise HTTPException(
            status_code=409,
            detail=(
                f'Soal ini masih menjadi bagian dari latihan terbit "{published_practice[0]}". '
                "Lepaskan atau nonaktifkan latihan tersebut terlebih dahulu."
            ),
        )

    # -----------------------------------------------------
    # Cegah menghapus soal yang masih dipakai di tryout AKTIF
    # (soal yang hanya menempel di tryout draf/nonaktif boleh dilepas otomatis)
    # -----------------------------------------------------
    active_tryout_titles = [
        row[0]
        for row in db.query(Tryout.title)
        .join(TryoutQuestion, TryoutQuestion.tryout_id == Tryout.id)
        .filter(
            TryoutQuestion.question_id == question.id,
            Tryout.is_active.is_(True),
        )
        .distinct()
        .all()
    ]
    if active_tryout_titles:
        raise HTTPException(
            status_code=400,
            detail=(
                "Soal ini tidak dapat dihapus karena masih "
                "digunakan pada tryout aktif: "
                + ", ".join(f'"{title}"' for title in active_tryout_titles)
                + ". Hapus soal ini dari tryout tersebut terlebih dahulu."
            ),
        )

    # Lepaskan relasi paket draf/nonaktif & bersihkan bookmark/opsi
    affected_tryout_ids = [
        row[0]
        for row in db.query(TryoutQuestion.tryout_id)
        .filter(TryoutQuestion.question_id == question.id)
        .all()
    ]
    db.query(TryoutQuestion).filter(
        TryoutQuestion.question_id == question.id
    ).delete(synchronize_session=False)
    db.query(PracticeQuestion).filter(
        PracticeQuestion.question_id == question.id
    ).delete(synchronize_session=False)
    db.query(StudentQuestionBookmark).filter(
        StudentQuestionBookmark.question_id == question.id
    ).delete(synchronize_session=False)
    db.query(QuestionOption).filter(
        QuestionOption.question_id == question.id
    ).delete(synchronize_session=False)

    db.delete(question)
    db.flush()

    for tid in set(affected_tryout_ids):
        tryout_obj = db.query(Tryout).filter(Tryout.id == tid).first()
        if tryout_obj:
            tryout_obj.total_questions = (
                db.query(TryoutQuestion)
                .filter(TryoutQuestion.tryout_id == tid)
                .count()
            )

    db.commit()

    return {
        "success": True,
        "message": "Soal berhasil dihapus"
    }


# =========================================================
# GAMBAR SOAL
#
# Sengaja endpoint TERPISAH dari create/update soal (bukan field di
# QuestionCreate/QuestionUpdate), karena upload gambar itu multipart
# (UploadFile), sedangkan create/update soal itu body JSON biasa --
# mencampur keduanya di 1 endpoint bikin schema-nya rumit tanpa
# manfaat nyata. Pola ini sama seperti impor soal dari dokumen
# (prepare_document_extraction dkk di atas) yang juga endpoint
# terpisah dari create_question.
#
# Response GET /api/questions (list) & GET /api/questions/{id} TIDAK
# ikut membawa bytes gambar -- cuma field has_image (lihat
# QuestionResponse di schemas.py & property has_image di
# models.py). Bytes gambar baru diambil kalau benar-benar mau
# ditampilkan, lewat endpoint GET di bawah ini, dipanggil langsung
# oleh <img src="..."> di frontend.
# =========================================================

@router.post("/{question_id}/image", response_model=QuestionResponse)
async def upload_question_image(
    question_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    question = (
        db.query(Question)
        .filter(Question.id == question_id)
        .first()
    )

    if not question:

        raise HTTPException(
            status_code=404,
            detail="Soal tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, question)
    if not can_manage_content(current_user, question):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin mengubah gambar soal ini")

    raw_bytes = await file.read()

    # process_question_image() sendiri yang validasi ukuran & format,
    # dan mengembalikan bytes WebP siap simpan (lihat image_service.py
    # untuk detail aturan resize/kompresinya).
    webp_bytes = image_service.process_question_image(raw_bytes)

    question.image_data = webp_bytes
    question.image_mime_type = image_service.OUTPUT_MIME_TYPE

    db.commit()
    db.refresh(question)

    question.options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == question.id)
        .order_by(QuestionOption.option_code)
        .all()
    )

    return question


@router.get("/{question_id}/image")
def get_question_image(
    question_id: int,
    db: Session = Depends(get_db),
    # ADMIN/GURU: mengelola bank soal. SISWA: melihat gambar soal
    # yang sedang dikerjakan saat tryout -- gambar bukan informasi
    # rahasia seperti jawaban benar, jadi aman ditampilkan ke siswa
    # yang sudah login (sama levelnya dengan question_text sendiri,
    # yang juga sudah terlihat siswa lewat endpoint attempt).
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU, Role.SISWA)
    )
):

    question = (
        db.query(Question)
        .filter(Question.id == question_id)
        .with_for_update()
        .first()
    )

    if not question or not question.image_data:

        raise HTTPException(
            status_code=404,
            detail="Soal ini tidak punya gambar"
        )

    if (
        not is_super_admin(current_user)
        and getattr(question, "visibility", "ORG") != "PUBLIC"
        and question.organization_id != get_user_org_id(current_user)
    ):
        raise HTTPException(
            status_code=403,
            detail="Akses gambar ditolak: soal berada di luar organisasi Anda",
        )

    return Response(
        content=question.image_data,
        media_type=question.image_mime_type or "image/webp",
        # Gambar hasil proses immutable (upload baru = bytes baru,
        # bukan modifikasi in-place) -- aman di-cache lama oleh
        # browser, mengurangi request berulang tiap kali soal yang
        # sama tampil lagi (mis. siswa balik ke soal sebelumnya saat
        # ujian).
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.delete("/{question_id}/image", response_model=QuestionResponse)
def delete_question_image(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(Role.ADMIN, Role.GURU)
    )
):

    question = (
        db.query(Question)
        .filter(Question.id == question_id)
        .with_for_update()
        .first()
    )

    if not question:

        raise HTTPException(
            status_code=404,
            detail="Soal tidak ditemukan"
        )

    ensure_same_org_or_super_admin(current_user, question)
    if not can_manage_content(current_user, question):
        raise HTTPException(status_code=403, detail="Tidak memiliki izin menghapus gambar soal ini")

    question.image_data = None
    question.image_mime_type = None

    db.commit()
    db.refresh(question)

    question.options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == question.id)
        .order_by(QuestionOption.option_code)
        .all()
    )

    return question


def _parse_auto_tag_items(ai_result) -> list[dict]:
    if isinstance(ai_result, dict):
        items = ai_result.get("items")
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
        if "question_id" in ai_result or "materi" in ai_result:
            return [ai_result]
    elif isinstance(ai_result, list):
        return [item for item in ai_result if isinstance(item, dict)]
    return []


@router.post("/auto-tag-batch", response_model=AutoTagBatchResponse)
async def auto_tag_questions_batch(
    request_data: AutoTagBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    base_query = apply_org_filter(db.query(Question), Question, current_user).filter(
        (Question.materi == None)
        | (Question.materi == "")
        | (Question.fase == None)
        | (Question.fase == "")
        | (Question.kelas == None)
        | (Question.kelas == "")
    )
    if current_user.role == Role.GURU or request_data.only_mine:
        base_query = base_query.filter(Question.created_by == current_user.id)
    if request_data.subject_id is not None:
        base_query = base_query.filter(Question.subject_id == request_data.subject_id)

    total_untagged = base_query.count()
    if total_untagged == 0:
        return AutoTagBatchResponse(
            processed_count=0,
            remaining_count=0,
            items=[],
            message="Semua soal sudah memiliki metadata kurikulum.",
        )

    batch_questions = (
        base_query.order_by(Question.id.desc()).limit(request_data.limit).all()
    )
    subject_ids = {q.subject_id for q in batch_questions}
    subjects_by_id = {
        s.id: s.name
        for s in db.query(Subject).filter(Subject.id.in_(subject_ids)).all()
    }

    prompt_items = [
        {
            "id": q.id,
            "subject_name": subjects_by_id.get(q.subject_id, "Umum"),
            "question_text": "\n".join(
                part.strip()
                for part in (q.stimulus_text, q.question_text)
                if part and part.strip()
            ),
        }
        for q in batch_questions
    ]
    prompt = curriculum_catalog.build_auto_tag_prompt(prompt_items)
    enforce_ai_daily_quota(db, current_user, action="AUTO_TAG_BATCH")
    ai_result = await ai_providers.call_active_provider(prompt, db, larger_output=True)
    parsed_items = _parse_auto_tag_items(ai_result)
    parsed_by_id = {}
    for item in parsed_items:
        qid = item.get("question_id")
        if qid is not None:
            try:
                parsed_by_id[int(qid)] = item
            except (TypeError, ValueError):
                continue

    updated_items: list[AutoTagQuestionResponse] = []
    for question in batch_questions:
        raw_tag = parsed_by_id.get(question.id)
        if not raw_tag:
            continue
        tags = curriculum_catalog.normalize_curriculum_tags(
            subjects_by_id.get(question.subject_id),
            raw_tag.get("materi"),
            raw_tag.get("sub_materi"),
            raw_tag.get("fase"),
            raw_tag.get("kelas"),
        )
        question.materi = tags["materi"]
        question.sub_materi = tags["sub_materi"]
        question.fase = tags["fase"]
        question.kelas = tags["kelas"]
        ai_difficulty = curriculum_catalog.normalize_difficulty(raw_tag.get("difficulty"))
        if ai_difficulty in ALLOWED_DIFFICULTIES:
            question.difficulty = ai_difficulty
        updated_items.append(
            AutoTagQuestionResponse(
                question_id=question.id,
                materi=question.materi,
                sub_materi=question.sub_materi,
                fase=question.fase,
                kelas=question.kelas,
                difficulty=question.difficulty,
            )
        )

    db.commit()
    remaining = max(0, total_untagged - len(updated_items))
    return AutoTagBatchResponse(
        processed_count=len(updated_items),
        remaining_count=remaining,
        items=updated_items,
        message=(
            f"{len(updated_items)} soal berhasil diklasifikasikan"
            + (f", tersisa {remaining} soal lagi." if remaining > 0 else ".")
        ),
    )


@router.post("/{question_id}/auto-tag", response_model=AutoTagQuestionResponse)
async def auto_tag_single_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Soal tidak ditemukan")
    ensure_same_org_or_super_admin(current_user, question)
    if not can_manage_content(current_user, question):
        raise HTTPException(
            status_code=403,
            detail="Tidak memiliki izin mengklasifikasikan soal ini.",
        )
    if current_user.role == Role.GURU and question.created_by != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Guru hanya dapat mengklasifikasikan soal yang dibuat sendiri.",
        )

    subject = db.query(Subject).filter(Subject.id == question.subject_id).first()
    subject_name = subject.name if subject else None

    prompt = curriculum_catalog.build_auto_tag_prompt(
        [
            {
                "id": question.id,
                "subject_name": subject_name or "Umum",
                "question_text": "\n".join(
                    part.strip()
                    for part in (question.stimulus_text, question.question_text)
                    if part and part.strip()
                ),
            }
        ]
    )
    ai_result = await ai_providers.call_active_provider(prompt, db, larger_output=False)
    parsed_items = _parse_auto_tag_items(ai_result)
    raw_tag = parsed_items[0] if parsed_items else {}

    tags = curriculum_catalog.normalize_curriculum_tags(
        subject_name,
        raw_tag.get("materi"),
        raw_tag.get("sub_materi"),
        raw_tag.get("fase"),
        raw_tag.get("kelas"),
    )
    question.materi = tags["materi"]
    question.sub_materi = tags["sub_materi"]
    question.fase = tags["fase"]
    question.kelas = tags["kelas"]
    ai_difficulty = curriculum_catalog.normalize_difficulty(raw_tag.get("difficulty"))
    if ai_difficulty in ALLOWED_DIFFICULTIES:
        question.difficulty = ai_difficulty
    db.commit()

    return AutoTagQuestionResponse(
        question_id=question.id,
        materi=question.materi,
        sub_materi=question.sub_materi,
        fase=question.fase,
        kelas=question.kelas,
        difficulty=question.difficulty,
    )


import difflib
