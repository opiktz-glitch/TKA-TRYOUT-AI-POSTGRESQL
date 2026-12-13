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
) -> Question:
    cloned_q = Question(
        subject_id=orig.subject_id,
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
        is_active=True,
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

    if norm_type == "QUESTION":
        cloned = _clone_single_question(db, item, target_org_id, current_user.id)
        db.commit()
        return {"success": True, "content_type": "QUESTION", "cloned_id": cloned.id}

    if norm_type == "TRYOUT":
        cloned_tryout = Tryout(
            title=f"{item.title} (Salinan)",
            description=item.description,
            subject_id=item.subject_id,
            grade=item.grade,
            duration_minutes=item.duration_minutes,
            total_questions=item.total_questions,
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

        tq_rows = (
            db.query(TryoutQuestion, Question)
            .join(Question, Question.id == TryoutQuestion.question_id)
            .filter(TryoutQuestion.tryout_id == item.id)
            .order_by(TryoutQuestion.question_number.asc())
            .all()
        )
        for tq, orig_q in tq_rows:
            cloned_q = _clone_single_question(db, orig_q, target_org_id, current_user.id)
            db.add(
                TryoutQuestion(
                    tryout_id=cloned_tryout.id,
                    question_id=cloned_q.id,
                    question_number=tq.question_number,
                )
            )
        record_audit_log(
            db,
            current_user,
            "CLONE_TRYOUT",
            target_type="tryout",
            target_id=cloned_tryout.id,
            detail=f"Menyalin tryout #{item.id} ke organisasi #{target_org_id}",
        )
        db.commit()
        return {"success": True, "content_type": "TRYOUT", "cloned_id": cloned_tryout.id}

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

    pq_rows = (
        db.query(PracticeQuestion, Question)
        .join(Question, Question.id == PracticeQuestion.question_id)
        .filter(PracticeQuestion.practice_id == item.id)
        .order_by(PracticeQuestion.question_number.asc())
        .all()
    )
    for pq, orig_q in pq_rows:
        cloned_q = _clone_single_question(db, orig_q, target_org_id, current_user.id)
        db.add(
            PracticeQuestion(
                practice_id=cloned_practice.id,
                question_id=cloned_q.id,
                question_number=pq.question_number,
            )
        )
    record_audit_log(
        db,
        current_user,
        "CLONE_PRACTICE",
        target_type="practice",
        target_id=cloned_practice.id,
        detail=f"Menyalin latihan #{item.id} ke organisasi #{target_org_id}",
    )
    db.commit()
    return {"success": True, "content_type": "PRACTICE", "cloned_id": cloned_practice.id}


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
                    "organization_name": org_name or "Platform",
                    "created_at": p.created_at,
                }
            )

    return {"items": items, "total": len(items)}
