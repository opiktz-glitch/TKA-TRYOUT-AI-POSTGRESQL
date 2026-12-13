"""Router berbagi konten PUBLIC, moderasi Super Admin, clone, dan katalog publik (Tahap 6)."""

from audit_log import record_audit_log
from database import get_db, utc_now
from dependencies import require_role
from fastapi import APIRouter, Depends, HTTPException, Query
from models import (
    ContentShareRequest,
    Notification,
    Organization,
    Practice,
    PracticeQuestion,
    Question,
    QuestionOption,
    Subject,
    Tryout,
    TryoutQuestion,
    User,
)
from pydantic import BaseModel, Field
from question_codes import generate_next_question_code
from roles import Role
from sqlalchemy import func
from sqlalchemy.orm import Session
from tenant_scope import (
    ensure_same_org_or_super_admin,
    get_user_org_id,
    is_super_admin,
    require_super_admin,
    resolve_write_org_id,
)

router = APIRouter(tags=["Content Sharing & Catalog"])

_TYPE_MAP = {
    "tryouts": ("TRYOUT", Tryout),
    "practices": ("PRACTICE", Practice),
    "questions": ("QUESTION", Question),
}


def _resolve_model(content_type: str):
    key = (content_type or "").strip().lower()
    if key not in _TYPE_MAP:
        raise HTTPException(status_code=400, detail="Tipe konten tidak valid.")
    return _TYPE_MAP[key]


def _clone_single_question(
    db: Session,
    orig: Question,
    target_org_id: int,
    creator_id: int,
    *,
    is_active: bool = True,
    reserved_codes: set[str] | None = None,
) -> Question:
    new_code = generate_next_question_code(
        db,
        orig.subject_id,
        target_org_id,
        reserved_codes=reserved_codes,
    )
    cloned_q = Question(
        subject_id=orig.subject_id,
        question_code=new_code,
        stimulus_text=orig.stimulus_text,
        question_text=orig.question_text,
        image_position=orig.image_position,
        question_type=orig.question_type,
        difficulty=orig.difficulty,
        true_label=orig.true_label,
        false_label=orig.false_label,
        correct_answer=orig.correct_answer,
        explanation=orig.explanation,
        materi=orig.materi,
        sub_materi=orig.sub_materi,
        fase=orig.fase,
        kelas=orig.kelas,
        points=orig.points,
        is_active=is_active,
        source=orig.source,
        created_by=creator_id,
        image_data=orig.image_data,
        image_mime_type=orig.image_mime_type,
        organization_id=target_org_id,
        visibility="ORG",
        source_question_id=orig.id,
    )
    db.add(cloned_q)
    db.flush()

    options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == orig.id)
        .order_by(QuestionOption.option_code.asc())
        .all()
    )
    for opt in options:
        db.add(
            QuestionOption(
                question_id=cloned_q.id,
                option_code=opt.option_code,
                option_text=opt.option_text,
                is_correct=opt.is_correct,
            )
        )
    return cloned_q


class SubmitPublicRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class RejectPublicRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class CloneContentRequest(BaseModel):
    question_ids: list[int] | None = Field(default=None)
    save_questions_as_draft: bool = Field(default=True)
    target_mode: str = Field(default="PACKAGE")  # "PACKAGE" | "BANK_ONLY"
    allow_duplicate: bool = Field(default=False)


@router.post("/api/content/{content_type}/{content_id}/submit-public")
def submit_content_public(
    content_type: str,
    content_id: int,
    payload: SubmitPublicRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    norm_type, model = _resolve_model(content_type)
    item = db.query(model).filter(model.id == content_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Konten tidak ditemukan.")
    ensure_same_org_or_super_admin(current_user, item, detail="Konten tidak ditemukan.")

    if current_user.role == Role.GURU and getattr(item, "created_by", None) != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Guru hanya dapat mengajukan konten yang dibuat sendiri.",
        )

    if getattr(item, "visibility", "ORG") == "PUBLIC":
        return {"success": True, "status": "APPROVED", "visibility": "PUBLIC"}

    if is_super_admin(current_user):
        item.visibility = "PUBLIC"
        record_audit_log(
            db,
            current_user,
            "PUBLISH_CONTENT_PUBLIC",
            target_type=norm_type.lower(),
            target_id=item.id,
            detail=f"Super Admin menerbitkan {norm_type} #{item.id} ke PUBLIC",
        )
        db.commit()
        return {"success": True, "status": "APPROVED", "visibility": "PUBLIC"}

    org_id = get_user_org_id(current_user)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org or not getattr(org, "allow_content_sharing", False):
        raise HTTPException(
            status_code=403,
            detail="Organisasi Anda belum diizinkan mengajukan konten ke katalog publik.",
        )

    existing = (
        db.query(ContentShareRequest.id)
        .filter(
            ContentShareRequest.content_type == norm_type,
            ContentShareRequest.content_id == content_id,
            ContentShareRequest.status == "PENDING",
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Konten ini sudah memiliki pengajuan publik yang menunggu tinjauan.",
        )

    req_row = ContentShareRequest(
        organization_id=org_id,
        content_type=norm_type,
        content_id=content_id,
        requested_by=current_user.id,
        note=(payload.note.strip() if payload and payload.note else None),
        status="PENDING",
    )
    db.add(req_row)
    db.flush()
    record_audit_log(
        db,
        current_user,
        "SUBMIT_PUBLIC_REQUEST",
        target_type=norm_type.lower(),
        target_id=content_id,
        detail=f"Mengajukan {norm_type} #{content_id} ke katalog publik",
    )
    db.commit()
    return {"success": True, "request_id": req_row.id, "status": "PENDING"}


@router.get("/api/moderation/public-requests")
def list_public_moderation_requests(
    status: str | None = Query(default="PENDING"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    query = (
        db.query(ContentShareRequest, Organization.name, User.full_name, User.username)
        .join(Organization, Organization.id == ContentShareRequest.organization_id)
        .outerjoin(User, User.id == ContentShareRequest.requested_by)
    )
    if status and status.strip().upper() != "ALL":
        query = query.filter(ContentShareRequest.status == status.strip().upper())
    rows = query.order_by(ContentShareRequest.created_at.asc()).all()

    results = []
    for req_row, org_name, full_name, username in rows:
        title = f"{req_row.content_type} #{req_row.content_id}"
        if req_row.content_type == "TRYOUT":
            t = db.query(Tryout.title).filter(Tryout.id == req_row.content_id).first()
            if t:
                title = t[0]
        elif req_row.content_type == "PRACTICE":
            p = db.query(Practice.title).filter(Practice.id == req_row.content_id).first()
            if p:
                title = p[0]
        elif req_row.content_type == "QUESTION":
            q = db.query(Question.question_text).filter(Question.id == req_row.content_id).first()
            if q and q[0]:
                title = q[0][:100]

        results.append(
            {
                "id": req_row.id,
                "content_type": req_row.content_type,
                "content_id": req_row.content_id,
                "title": title,
                "organization_name": org_name,
                "requested_by_name": full_name or username or "-",
                "note": req_row.note,
                "status": req_row.status,
                "reject_reason": req_row.reject_reason,
                "created_at": req_row.created_at,
            }
        )
    return results


@router.post("/api/moderation/public-requests/{req_id}/approve")
def approve_public_request(
    req_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    req_row = (
        db.query(ContentShareRequest)
        .filter(ContentShareRequest.id == req_id)
        .with_for_update()
        .first()
    )
    if not req_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if req_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Pengajuan sudah diproses.")

    model_map = {"TRYOUT": Tryout, "PRACTICE": Practice, "QUESTION": Question}
    model = model_map[req_row.content_type]
    item = db.query(model).filter(model.id == req_row.content_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Konten yang diajukan sudah tidak ada.")

    item.visibility = "PUBLIC"
    if req_row.content_type == "TRYOUT":
        q_ids = [
            r[0]
            for r in db.query(TryoutQuestion.question_id)
            .filter(TryoutQuestion.tryout_id == item.id)
            .all()
        ]
        if q_ids:
            db.query(Question).filter(Question.id.in_(q_ids)).update(
                {"visibility": "PUBLIC"}, synchronize_session=False
            )
    elif req_row.content_type == "PRACTICE":
        q_ids = [
            r[0]
            for r in db.query(PracticeQuestion.question_id)
            .filter(PracticeQuestion.practice_id == item.id)
            .all()
        ]
        if q_ids:
            db.query(Question).filter(Question.id.in_(q_ids)).update(
                {"visibility": "PUBLIC"}, synchronize_session=False
            )

    req_row.status = "APPROVED"
    req_row.reviewed_by = current_user.id
    req_row.reviewed_at = utc_now()

    if req_row.requested_by:
        db.add(
            Notification(
                user_id=req_row.requested_by,
                title="Pengajuan Konten Publik Disetujui",
                message=f"{req_row.content_type} #{req_row.content_id} telah disetujui tampil di katalog publik.",
                link="/katalog",
            )
        )

    record_audit_log(
        db,
        current_user,
        "APPROVE_PUBLIC_CONTENT",
        target_type=req_row.content_type.lower(),
        target_id=req_row.content_id,
        detail=f"Menyetujui pengajuan publik #{req_row.id}",
    )
    db.commit()
    return {"success": True, "status": "APPROVED"}


@router.post("/api/moderation/public-requests/{req_id}/reject")
def reject_public_request(
    req_id: int,
    payload: RejectPublicRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    req_row = (
        db.query(ContentShareRequest)
        .filter(ContentShareRequest.id == req_id)
        .with_for_update()
        .first()
    )
    if not req_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if req_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Pengajuan sudah diproses.")

    reason = payload.reason.strip()
    req_row.status = "REJECTED"
    req_row.reject_reason = reason
    req_row.reviewed_by = current_user.id
    req_row.reviewed_at = utc_now()

    if req_row.requested_by:
        db.add(
            Notification(
                user_id=req_row.requested_by,
                title="Pengajuan Konten Publik Ditolak",
                message=f"{req_row.content_type} #{req_row.content_id} ditolak: {reason}",
            )
        )

    record_audit_log(
        db,
        current_user,
        "REJECT_PUBLIC_CONTENT",
        target_type=req_row.content_type.lower(),
        target_id=req_row.content_id,
        detail=f"Menolak pengajuan publik #{req_row.id}: {reason}",
    )
    db.commit()
    return {"success": True, "status": "REJECTED"}


@router.post("/api/content/{content_type}/{content_id}/clone")
def clone_public_content(
    content_type: str,
    content_id: int,
    payload: CloneContentRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    norm_type, model = _resolve_model(content_type)
    item = db.query(model).filter(model.id == content_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Konten tidak ditemukan.")

    target_org_id = resolve_write_org_id(current_user)
    if (
        getattr(item, "visibility", "ORG") != "PUBLIC"
        and getattr(item, "organization_id", None) != target_org_id
        and not is_super_admin(current_user)
    ):
        raise HTTPException(
            status_code=403,
            detail="Hanya konten PUBLIC atau milik organisasi Anda yang dapat disalin.",
        )

    if getattr(item, "organization_id", None) == target_org_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "Konten ini sudah milik organisasi Anda. "
                "Kelola langsung dari menu Tryout/Latihan atau Bank Soal agar tidak terjadi duplikasi."
            ),
        )

    save_as_draft = (
        payload.save_questions_as_draft if payload is not None else True
    )
    q_active = not save_as_draft
    target_mode = (
        (payload.target_mode or "PACKAGE").strip().upper()
        if payload is not None
        else "PACKAGE"
    )
    if target_mode not in ("PACKAGE", "BANK_ONLY"):
        raise HTTPException(
            status_code=400,
            detail="Mode tujuan salin harus 'PACKAGE' atau 'BANK_ONLY'.",
        )
    allow_duplicate = bool(payload.allow_duplicate) if payload is not None else False
    selected_q_ids = (
        set(payload.question_ids)
        if (payload is not None and payload.question_ids is not None)
        else None
    )
    reserved_codes: set[str] = set()

    if norm_type == "QUESTION":
        if not allow_duplicate:
            exists_q = (
                db.query(Question.id)
                .filter(
                    Question.organization_id == target_org_id,
                    Question.source_question_id == item.id,
                )
                .first()
            )
            if exists_q:
                raise HTTPException(
                    status_code=409,
                    detail="Soal ini sudah pernah disalin ke organisasi Anda.",
                )
        cloned = _clone_single_question(
            db,
            item,
            target_org_id,
            current_user.id,
            is_active=q_active,
            reserved_codes=reserved_codes,
        )
        db.commit()
        return {
            "success": True,
            "content_type": "QUESTION",
            "target_mode": "BANK_ONLY",
            "cloned_id": cloned.id,
            "question_code": cloned.question_code,
            "questions_as_draft": save_as_draft,
        }

    if norm_type == "TRYOUT":
        if target_mode == "PACKAGE" and not allow_duplicate:
            exists_t = (
                db.query(Tryout.id)
                .filter(
                    Tryout.organization_id == target_org_id,
                    Tryout.source_tryout_id == item.id,
                )
                .first()
            )
            if exists_t:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Paket tryout ini sudah pernah disalin ke organisasi Anda. "
                        "Aktifkan opsi salin ulang jika memang ingin membuat salinan baru dengan kode soal berbeda."
                    ),
                )

        tq_rows = (
            db.query(TryoutQuestion, Question)
            .join(Question, Question.id == TryoutQuestion.question_id)
            .filter(TryoutQuestion.tryout_id == item.id)
            .order_by(TryoutQuestion.question_number.asc())
            .all()
        )
        if selected_q_ids is not None:
            tq_rows = [
                (tq, orig_q)
                for tq, orig_q in tq_rows
                if orig_q.id in selected_q_ids
            ]
            if not tq_rows:
                raise HTTPException(
                    status_code=400,
                    detail="Pilih minimal 1 soal untuk disalin.",
                )

        if target_mode == "BANK_ONLY":
            cloned_q_ids: list[int] = []
            for _tq, orig_q in tq_rows:
                cloned_q = _clone_single_question(
                    db,
                    orig_q,
                    target_org_id,
                    current_user.id,
                    is_active=q_active,
                    reserved_codes=reserved_codes,
                )
                cloned_q_ids.append(cloned_q.id)
            record_audit_log(
                db,
                current_user,
                "CLONE_TRYOUT_TO_BANK",
                target_type="tryout",
                target_id=item.id,
                detail=(
                    f"Menyalin {len(cloned_q_ids)} soal dari tryout #{item.id} "
                    f"ke Bank Soal organisasi #{target_org_id} (draft={save_as_draft})"
                ),
            )
            db.commit()
            return {
                "success": True,
                "content_type": "TRYOUT",
                "target_mode": "BANK_ONLY",
                "cloned_id": None,
                "cloned_questions": len(cloned_q_ids),
                "cloned_question_ids": cloned_q_ids,
                "questions_as_draft": save_as_draft,
            }

        cloned_tryout = Tryout(
            title=f"{item.title} (Salinan)",
            description=item.description,
            subject_id=item.subject_id,
            grade=item.grade,
            duration_minutes=item.duration_minutes,
            total_questions=len(tq_rows) if tq_rows else item.total_questions,
            max_score=item.max_score,
            weight_pg=item.weight_pg,
            weight_mcma=item.weight_mcma,
            weight_bs=item.weight_bs,
            difficulty=item.difficulty,
            created_by=current_user.id,
            is_active=False,
            organization_id=target_org_id,
            visibility="ORG",
            source_tryout_id=item.id,
        )
        db.add(cloned_tryout)
        db.flush()

        for idx, (_tq, orig_q) in enumerate(tq_rows, start=1):
            cloned_q = _clone_single_question(
                db,
                orig_q,
                target_org_id,
                current_user.id,
                is_active=q_active,
                reserved_codes=reserved_codes,
            )
            db.add(
                TryoutQuestion(
                    tryout_id=cloned_tryout.id,
                    question_id=cloned_q.id,
                    question_number=idx,
                )
            )
        record_audit_log(
            db,
            current_user,
            "CLONE_TRYOUT",
            target_type="tryout",
            target_id=cloned_tryout.id,
            detail=(
                f"Menyalin tryout #{item.id} ({len(tq_rows)} soal, "
                f"draft={save_as_draft}) ke organisasi #{target_org_id}"
            ),
        )
        db.commit()
        return {
            "success": True,
            "content_type": "TRYOUT",
            "target_mode": "PACKAGE",
            "cloned_id": cloned_tryout.id,
            "cloned_questions": len(tq_rows),
            "questions_as_draft": save_as_draft,
        }

    if target_mode == "PACKAGE" and not allow_duplicate:
        exists_p = (
            db.query(Practice.id)
            .filter(
                Practice.organization_id == target_org_id,
                Practice.source_practice_id == item.id,
            )
            .first()
        )
        if exists_p:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Paket latihan ini sudah pernah disalin ke organisasi Anda. "
                    "Aktifkan opsi salin ulang jika memang ingin membuat salinan baru dengan kode soal berbeda."
                ),
            )

    pq_rows = (
        db.query(PracticeQuestion, Question)
        .join(Question, Question.id == PracticeQuestion.question_id)
        .filter(PracticeQuestion.practice_id == item.id)
        .order_by(PracticeQuestion.question_number.asc())
        .all()
    )
    if selected_q_ids is not None:
        pq_rows = [
            (pq, orig_q)
            for pq, orig_q in pq_rows
            if orig_q.id in selected_q_ids
        ]
        if not pq_rows:
            raise HTTPException(
                status_code=400,
                detail="Pilih minimal 1 soal untuk disalin.",
            )

    if target_mode == "BANK_ONLY":
        cloned_q_ids = []
        for _pq, orig_q in pq_rows:
            cloned_q = _clone_single_question(
                db,
                orig_q,
                target_org_id,
                current_user.id,
                is_active=q_active,
                reserved_codes=reserved_codes,
            )
            cloned_q_ids.append(cloned_q.id)
        record_audit_log(
            db,
            current_user,
            "CLONE_PRACTICE_TO_BANK",
            target_type="practice",
            target_id=item.id,
            detail=(
                f"Menyalin {len(cloned_q_ids)} soal dari latihan #{item.id} "
                f"ke Bank Soal organisasi #{target_org_id} (draft={save_as_draft})"
            ),
        )
        db.commit()
        return {
            "success": True,
            "content_type": "PRACTICE",
            "target_mode": "BANK_ONLY",
            "cloned_id": None,
            "cloned_questions": len(cloned_q_ids),
            "cloned_question_ids": cloned_q_ids,
            "questions_as_draft": save_as_draft,
        }

    cloned_practice = Practice(
        title=f"{item.title} (Salinan)",
        description=item.description,
        subject_id=item.subject_id,
        created_by=current_user.id,
        status="DRAFT",
        shuffle_questions=item.shuffle_questions,
        shuffle_options=item.shuffle_options,
        organization_id=target_org_id,
        visibility="ORG",
        source_practice_id=item.id,
    )
    db.add(cloned_practice)
    db.flush()

    for idx, (_pq, orig_q) in enumerate(pq_rows, start=1):
        cloned_q = _clone_single_question(
            db,
            orig_q,
            target_org_id,
            current_user.id,
            is_active=q_active,
            reserved_codes=reserved_codes,
        )
        db.add(
            PracticeQuestion(
                practice_id=cloned_practice.id,
                question_id=cloned_q.id,
                question_number=idx,
            )
        )
    record_audit_log(
        db,
        current_user,
        "CLONE_PRACTICE",
        target_type="practice",
        target_id=cloned_practice.id,
        detail=(
            f"Menyalin latihan #{item.id} ({len(pq_rows)} soal, "
            f"draft={save_as_draft}) ke organisasi #{target_org_id}"
        ),
    )
    db.commit()
    return {
        "success": True,
        "content_type": "PRACTICE",
        "target_mode": "PACKAGE",
        "cloned_id": cloned_practice.id,
        "cloned_questions": len(pq_rows),
        "questions_as_draft": save_as_draft,
    }


@router.get("/api/catalog/cloned-sources")
def get_cloned_catalog_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    """Daftar ID paket sumber katalog yang sudah pernah disalin ke organisasi saat ini."""
    org_id = get_user_org_id(current_user)
    if not org_id:
        return {"tryout_ids": [], "practice_ids": []}

    tryout_ids = [
        r[0]
        for r in db.query(Tryout.source_tryout_id)
        .filter(
            Tryout.organization_id == org_id,
            Tryout.source_tryout_id.isnot(None),
        )
        .distinct()
        .all()
    ]
    practice_ids = [
        r[0]
        for r in db.query(Practice.source_practice_id)
        .filter(
            Practice.organization_id == org_id,
            Practice.source_practice_id.isnot(None),
        )
        .distinct()
        .all()
    ]
    return {"tryout_ids": tryout_ids, "practice_ids": practice_ids}


@router.get("/api/catalog/{content_type}/{content_id}/preview")
def preview_public_catalog_item(
    content_type: str,
    content_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    """Pratinjau daftar soal paket PUBLIC untuk dipilih Admin/Guru sebelum menyalin."""
    norm_type, model = _resolve_model(content_type)
    if norm_type not in ("TRYOUT", "PRACTICE"):
        raise HTTPException(
            status_code=400,
            detail="Pratinjau hanya tersedia untuk paket Tryout atau Latihan.",
        )

    item = db.query(model).filter(model.id == content_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Paket tidak ditemukan.")

    user_org_id = get_user_org_id(current_user)
    if (
        getattr(item, "visibility", "ORG") != "PUBLIC"
        and getattr(item, "organization_id", None) != user_org_id
        and not is_super_admin(current_user)
    ):
        raise HTTPException(
            status_code=403,
            detail="Anda tidak memiliki akses pratinjau untuk paket ini.",
        )

    subject = db.query(Subject.name).filter(Subject.id == item.subject_id).first()
    org = (
        db.query(Organization.name)
        .filter(Organization.id == item.organization_id)
        .first()
        if item.organization_id
        else None
    )

    if norm_type == "TRYOUT":
        rows = (
            db.query(
                TryoutQuestion.question_number,
                Question.id,
                Question.question_type,
                Question.difficulty,
                Question.materi,
                Question.sub_materi,
                Question.stimulus_text,
                Question.question_text,
                Question.image_mime_type,
            )
            .join(Question, Question.id == TryoutQuestion.question_id)
            .filter(TryoutQuestion.tryout_id == item.id)
            .order_by(TryoutQuestion.question_number.asc())
            .all()
        )
    else:
        rows = (
            db.query(
                PracticeQuestion.question_number,
                Question.id,
                Question.question_type,
                Question.difficulty,
                Question.materi,
                Question.sub_materi,
                Question.stimulus_text,
                Question.question_text,
                Question.image_mime_type,
            )
            .join(Question, Question.id == PracticeQuestion.question_id)
            .filter(PracticeQuestion.practice_id == item.id)
            .order_by(PracticeQuestion.question_number.asc())
            .all()
        )

    q_ids = [r.id for r in rows]
    opts_by_qid: dict[int, list[dict]] = {}
    if q_ids:
        opt_rows = (
            db.query(
                QuestionOption.question_id,
                QuestionOption.option_code,
                QuestionOption.option_text,
            )
            .filter(QuestionOption.question_id.in_(q_ids))
            .order_by(QuestionOption.question_id.asc(), QuestionOption.option_code.asc())
            .all()
        )
        for o in opt_rows:
            opts_by_qid.setdefault(o.question_id, []).append(
                {"option_code": o.option_code, "option_text": o.option_text}
            )

    already_cloned_package = False
    already_cloned_q_ids: set[int] = set()
    if user_org_id:
        if norm_type == "TRYOUT":
            already_cloned_package = (
                db.query(Tryout.id)
                .filter(
                    Tryout.organization_id == user_org_id,
                    Tryout.source_tryout_id == item.id,
                )
                .first()
                is not None
            )
        else:
            already_cloned_package = (
                db.query(Practice.id)
                .filter(
                    Practice.organization_id == user_org_id,
                    Practice.source_practice_id == item.id,
                )
                .first()
                is not None
            )
        if q_ids:
            already_cloned_q_ids = {
                r[0]
                for r in db.query(Question.source_question_id)
                .filter(
                    Question.organization_id == user_org_id,
                    Question.source_question_id.in_(q_ids),
                )
                .all()
                if r[0] is not None
            }

    questions_out = [
        {
            "id": r.id,
            "question_number": r.question_number,
            "question_type": r.question_type,
            "difficulty": r.difficulty,
            "materi": r.materi,
            "sub_materi": r.sub_materi,
            "stimulus_text": r.stimulus_text,
            "question_text": r.question_text,
            "has_image": bool(r.image_mime_type),
            "already_cloned": r.id in already_cloned_q_ids,
            "options": opts_by_qid.get(r.id, []),
        }
        for r in rows
    ]

    return {
        "content_type": norm_type,
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "subject_name": subject[0] if subject else None,
        "organization_id": item.organization_id,
        "organization_name": org[0] if org else "Platform",
        "already_cloned": already_cloned_package,
        "total_questions": len(questions_out),
        "questions": questions_out,
    }


@router.get("/api/catalog")
def get_public_catalog(
    content_type: str = Query(default="all"),
    subject_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Katalog paket TRYOUT dan PRACTICE berstatus PUBLIC (aman untuk publik/siswa)."""
    items = []
    kind = (content_type or "all").strip().lower()
    kw = (search or "").strip().lower()

    if kind in ("all", "tryout", "tryouts"):
        tq = (
            db.query(Tryout, Subject.name, Organization.name)
            .join(Subject, Subject.id == Tryout.subject_id)
            .outerjoin(Organization, Organization.id == Tryout.organization_id)
            .filter(Tryout.visibility == "PUBLIC", Tryout.is_active.is_(True))
        )
        if subject_id is not None:
            tq = tq.filter(Tryout.subject_id == subject_id)
        if kw:
            tq = tq.filter(func.lower(Tryout.title).ilike(f"%{kw}%"))
        for t, subj_name, org_name in tq.order_by(Tryout.id.desc()).limit(50).all():
            items.append(
                {
                    "content_type": "TRYOUT",
                    "id": t.id,
                    "title": t.title,
                    "description": t.description,
                    "subject_id": t.subject_id,
                    "subject_name": subj_name,
                    "grade": t.grade,
                    "duration_minutes": t.duration_minutes,
                    "total_questions": t.total_questions,
                    "organization_id": t.organization_id,
                    "organization_name": org_name or "Platform",
                    "created_at": t.created_at,
                }
            )

    if kind in ("all", "practice", "practices"):
        pq = (
            db.query(Practice, Subject.name, Organization.name)
            .join(Subject, Subject.id == Practice.subject_id)
            .outerjoin(Organization, Organization.id == Practice.organization_id)
            .filter(Practice.visibility == "PUBLIC", Practice.status == "PUBLISHED")
        )
        if subject_id is not None:
            pq = pq.filter(Practice.subject_id == subject_id)
        if kw:
            pq = pq.filter(func.lower(Practice.title).ilike(f"%{kw}%"))
        q_counts = dict(
            db.query(PracticeQuestion.practice_id, func.count(PracticeQuestion.id))
            .group_by(PracticeQuestion.practice_id)
            .all()
        )
        for p, subj_name, org_name in pq.order_by(Practice.id.desc()).limit(50).all():
            items.append(
                {
                    "content_type": "PRACTICE",
                    "id": p.id,
                    "title": p.title,
                    "description": p.description,
                    "subject_id": p.subject_id,
                    "subject_name": subj_name,
                    "grade": None,
                    "duration_minutes": None,
                    "total_questions": q_counts.get(p.id, 0),
                    "organization_id": p.organization_id,
                    "organization_name": org_name or "Platform",
                    "created_at": p.created_at,
                }
            )

    return {"items": items, "total": len(items)}
