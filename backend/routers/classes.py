"""Router manajemen kelas (t_class) dan penugasan tryout per kelas (Tahap 5)."""

from datetime import datetime, timezone

from audit_log import record_audit_log
from database import get_db, utc_now
from dependencies import require_role
from fastapi import APIRouter, Depends, HTTPException
from models import (
    Attempt,
    ClassMember,
    ClassTeacher,
    OrgClass,
    Result,
    Student,
    Tryout,
    TryoutAssignment,
    User,
)
from pydantic import BaseModel, Field
from roles import Role
from sqlalchemy import func
from sqlalchemy.orm import Session
from tenant_scope import (
    apply_org_filter,
    ensure_same_org_or_super_admin,
    get_user_org_id,
    is_super_admin,
    resolve_write_org_id,
)

router = APIRouter(tags=["Classes"])


def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _get_class_or_404(db: Session, class_id: int, current_user: User) -> OrgClass:
    cls = db.query(OrgClass).filter(OrgClass.id == class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Kelas tidak ditemukan.")
    ensure_same_org_or_super_admin(current_user, cls, detail="Kelas tidak ditemukan.")
    return cls


def _ensure_can_manage_class(db: Session, cls: OrgClass, current_user: User) -> None:
    if is_super_admin(current_user) or current_user.role == Role.ADMIN:
        return
    if current_user.role == Role.GURU:
        teaches = (
            db.query(ClassTeacher.id)
            .filter(
                ClassTeacher.class_id == cls.id,
                ClassTeacher.user_id == current_user.id,
            )
            .first()
        )
        if teaches:
            return
    raise HTTPException(
        status_code=403,
        detail="Hanya Admin Organisasi atau Guru pengampu kelas yang dapat mengelola kelas ini.",
    )


class ClassCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    academic_year: str | None = Field(default=None, max_length=30)


class ClassUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    academic_year: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None


class ClassUserIdsRequest(BaseModel):
    user_ids: list[int] = Field(..., min_length=1)


class TryoutAssignRequest(BaseModel):
    class_id: int
    start_at: datetime | None = None
    end_at: datetime | None = None
    max_attempts: int | None = Field(default=None, ge=1, le=50)


@router.get("/api/classes")
def list_classes(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    query = apply_org_filter(db.query(OrgClass), OrgClass, current_user)
    if current_user.role == Role.GURU and not is_super_admin(current_user):
        taught_ids = [
            r[0]
            for r in db.query(ClassTeacher.class_id)
            .filter(ClassTeacher.user_id == current_user.id)
            .all()
        ]
        if not taught_ids:
            return []
        query = query.filter(OrgClass.id.in_(taught_ids))

    classes = query.order_by(OrgClass.id.desc()).all()
    class_ids = [c.id for c in classes]
    member_counts = (
        dict(
            db.query(ClassMember.class_id, func.count(ClassMember.id))
            .filter(ClassMember.class_id.in_(class_ids))
            .group_by(ClassMember.class_id)
            .all()
        )
        if class_ids
        else {}
    )
    teacher_counts = (
        dict(
            db.query(ClassTeacher.class_id, func.count(ClassTeacher.id))
            .filter(ClassTeacher.class_id.in_(class_ids))
            .group_by(ClassTeacher.class_id)
            .all()
        )
        if class_ids
        else {}
    )
    return [
        {
            "id": c.id,
            "organization_id": c.organization_id,
            "name": c.name,
            "academic_year": c.academic_year,
            "is_active": c.is_active,
            "member_count": member_counts.get(c.id, 0),
            "teacher_count": teacher_counts.get(c.id, 0),
            "created_at": c.created_at,
        }
        for c in classes
    ]


@router.post("/api/classes")
def create_class(
    payload: ClassCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nama kelas wajib diisi.")
    org_id = resolve_write_org_id(current_user)
    cls = OrgClass(
        organization_id=org_id,
        name=name,
        academic_year=(payload.academic_year or "").strip() or None,
        is_active=True,
        created_by=current_user.id,
    )
    db.add(cls)
    db.flush()
    record_audit_log(
        db,
        current_user,
        "CREATE_CLASS",
        target_type="class",
        target_id=cls.id,
        detail=f"Membuat kelas {cls.name}",
    )
    db.commit()
    db.refresh(cls)
    return {
        "id": cls.id,
        "organization_id": cls.organization_id,
        "name": cls.name,
        "academic_year": cls.academic_year,
        "is_active": cls.is_active,
        "member_count": 0,
        "teacher_count": 0,
        "created_at": cls.created_at,
    }


@router.patch("/api/classes/{class_id}")
def update_class(
    class_id: int,
    payload: ClassUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    if payload.name is not None:
        cls.name = payload.name.strip()
    if payload.academic_year is not None:
        cls.academic_year = payload.academic_year.strip() or None
    if payload.is_active is not None:
        cls.is_active = payload.is_active
    db.commit()
    return {
        "id": cls.id,
        "name": cls.name,
        "academic_year": cls.academic_year,
        "is_active": cls.is_active,
    }


@router.delete("/api/classes/{class_id}")
def delete_class(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    db.delete(cls)
    record_audit_log(
        db,
        current_user,
        "DELETE_CLASS",
        target_type="class",
        target_id=class_id,
        detail=f"Menghapus kelas {cls.name}",
    )
    db.commit()
    return {"success": True}


@router.get("/api/classes/{class_id}/members")
def list_class_members(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    _ensure_can_manage_class(db, cls, current_user)

    members = (
        db.query(User)
        .join(ClassMember, ClassMember.user_id == User.id)
        .filter(ClassMember.class_id == cls.id)
        .order_by(User.full_name, User.username)
        .all()
    )
    teachers = (
        db.query(User)
        .join(ClassTeacher, ClassTeacher.user_id == User.id)
        .filter(ClassTeacher.class_id == cls.id)
        .order_by(User.full_name, User.username)
        .all()
    )
    return {
        "class_id": cls.id,
        "name": cls.name,
        "members": [
            {"id": u.id, "username": u.username, "full_name": u.full_name, "email": u.email}
            for u in members
        ],
        "teachers": [
            {"id": u.id, "username": u.username, "full_name": u.full_name, "email": u.email}
            for u in teachers
        ],
    }


@router.post("/api/classes/{class_id}/members")
def add_class_members(
    class_id: int,
    payload: ClassUserIdsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    _ensure_can_manage_class(db, cls, current_user)

    users = (
        db.query(User)
        .filter(
            User.id.in_(payload.user_ids),
            User.organization_id == cls.organization_id,
            User.is_active.is_(True),
        )
        .all()
    )
    if len(users) != len(set(payload.user_ids)):
        raise HTTPException(
            status_code=400,
            detail="Sebagian user tidak ditemukan atau bukan anggota organisasi ini.",
        )

    existing = {
        r[0]
        for r in db.query(ClassMember.user_id)
        .filter(ClassMember.class_id == cls.id, ClassMember.user_id.in_(payload.user_ids))
        .all()
    }
    added = 0
    for uid in set(payload.user_ids):
        if uid not in existing:
            db.add(ClassMember(class_id=cls.id, user_id=uid))
            added += 1
    db.commit()
    return {"success": True, "added": added}


@router.delete("/api/classes/{class_id}/members/{user_id}")
def remove_class_member(
    class_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    _ensure_can_manage_class(db, cls, current_user)
    (
        db.query(ClassMember)
        .filter(ClassMember.class_id == cls.id, ClassMember.user_id == user_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"success": True}


@router.post("/api/classes/{class_id}/teachers")
def assign_class_teachers(
    class_id: int,
    payload: ClassUserIdsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    users = (
        db.query(User)
        .filter(
            User.id.in_(payload.user_ids),
            User.organization_id == cls.organization_id,
            User.role.in_([Role.GURU, Role.ADMIN]),
            User.is_active.is_(True),
        )
        .all()
    )
    if len(users) != len(set(payload.user_ids)):
        raise HTTPException(
            status_code=400,
            detail="Guru harus aktif, ber-role GURU/ADMIN, dan berasal dari organisasi ini.",
        )

    existing = {
        r[0]
        for r in db.query(ClassTeacher.user_id)
        .filter(ClassTeacher.class_id == cls.id, ClassTeacher.user_id.in_(payload.user_ids))
        .all()
    }
    added = 0
    for uid in set(payload.user_ids):
        if uid not in existing:
            db.add(ClassTeacher(class_id=cls.id, user_id=uid))
            added += 1
    db.commit()
    return {"success": True, "added": added}


@router.delete("/api/classes/{class_id}/teachers/{user_id}")
def remove_class_teacher(
    class_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    (
        db.query(ClassTeacher)
        .filter(ClassTeacher.class_id == cls.id, ClassTeacher.user_id == user_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"success": True}


@router.get("/api/tryouts/{tryout_id}/assignments")
def list_tryout_assignments(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    tryout = db.query(Tryout).filter(Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(status_code=404, detail="Tryout tidak ditemukan.")
    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan.")

    rows = (
        db.query(TryoutAssignment, OrgClass.name)
        .join(OrgClass, OrgClass.id == TryoutAssignment.class_id)
        .filter(TryoutAssignment.tryout_id == tryout.id)
        .order_by(OrgClass.name.asc())
        .all()
    )
    return [
        {
            "id": a.id,
            "tryout_id": a.tryout_id,
            "class_id": a.class_id,
            "class_name": class_name,
            "start_at": a.start_at,
            "end_at": a.end_at,
            "max_attempts": a.max_attempts,
            "created_at": a.created_at,
        }
        for a, class_name in rows
    ]


@router.post("/api/tryouts/{tryout_id}/assign")
def assign_tryout_to_class(
    tryout_id: int,
    payload: TryoutAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    tryout = db.query(Tryout).filter(Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(status_code=404, detail="Tryout tidak ditemukan.")
    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan.")

    cls = _get_class_or_404(db, payload.class_id, current_user)
    if cls.organization_id != tryout.organization_id:
        raise HTTPException(status_code=400, detail="Kelas dan tryout harus berada pada organisasi yang sama.")
    _ensure_can_manage_class(db, cls, current_user)

    start_at = _to_naive_utc(payload.start_at)
    end_at = _to_naive_utc(payload.end_at)
    if start_at and end_at and start_at >= end_at:
        raise HTTPException(status_code=400, detail="Jadwal mulai harus lebih awal dari jadwal selesai.")

    # Validasi jadwal kelas berada di dalam jendela global tryout (Bagian 7.4)
    if tryout.start_at and start_at and start_at < tryout.start_at:
        raise HTTPException(
            status_code=400,
            detail="Jadwal mulai kelas tidak boleh lebih awal dari jadwal global tryout.",
        )
    if tryout.end_at and end_at and end_at > tryout.end_at:
        raise HTTPException(
            status_code=400,
            detail="Jadwal selesai kelas tidak boleh melewati jadwal global tryout.",
        )

    existing = (
        db.query(TryoutAssignment)
        .filter(
            TryoutAssignment.tryout_id == tryout.id,
            TryoutAssignment.class_id == cls.id,
        )
        .first()
    )
    if existing:
        existing.start_at = start_at
        existing.end_at = end_at
        existing.max_attempts = payload.max_attempts
        row = existing
    else:
        row = TryoutAssignment(
            tryout_id=tryout.id,
            class_id=cls.id,
            organization_id=tryout.organization_id,
            start_at=start_at,
            end_at=end_at,
            max_attempts=payload.max_attempts,
            created_by=current_user.id,
        )
        db.add(row)
        db.flush()

    record_audit_log(
        db,
        current_user,
        "ASSIGN_TRYOUT_CLASS",
        target_type="tryout_assignment",
        target_id=row.id,
        detail=f"Menugaskan tryout #{tryout.id} ke kelas {cls.name}",
    )
    db.commit()
    return {
        "id": row.id,
        "tryout_id": row.tryout_id,
        "class_id": row.class_id,
        "start_at": row.start_at,
        "end_at": row.end_at,
        "max_attempts": row.max_attempts,
    }


@router.delete("/api/tryouts/{tryout_id}/assignments/{assignment_id}")
def delete_tryout_assignment(
    tryout_id: int,
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    tryout = db.query(Tryout).filter(Tryout.id == tryout_id).first()
    if not tryout:
        raise HTTPException(status_code=404, detail="Tryout tidak ditemukan.")
    ensure_same_org_or_super_admin(current_user, tryout, detail="Tryout tidak ditemukan.")
    (
        db.query(TryoutAssignment)
        .filter(
            TryoutAssignment.id == assignment_id,
            TryoutAssignment.tryout_id == tryout.id,
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"success": True}


@router.get("/api/classes/{class_id}/report")
def get_class_report(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    cls = _get_class_or_404(db, class_id, current_user)
    _ensure_can_manage_class(db, cls, current_user)

    member_user_ids = [
        r[0]
        for r in db.query(ClassMember.user_id)
        .filter(ClassMember.class_id == cls.id)
        .all()
    ]
    if not member_user_ids:
        return {"class_id": cls.id, "class_name": cls.name, "rows": []}

    rows = (
        db.query(Attempt, Tryout.title, Student.full_name, Result.score)
        .join(Student, Student.id == Attempt.student_id)
        .join(Tryout, Tryout.id == Attempt.tryout_id)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .filter(
            Student.user_id.in_(member_user_ids),
            Attempt.organization_id == cls.organization_id,
            Attempt.status != "IN_PROGRESS",
        )
        .order_by(Attempt.finished_at.desc())
        .all()
    )
    return {
        "class_id": cls.id,
        "class_name": cls.name,
        "rows": [
            {
                "attempt_id": attempt.id,
                "student_name": student_name,
                "tryout_title": tryout_title,
                "score": score if score is not None else attempt.score,
                "finished_at": attempt.finished_at,
            }
            for attempt, tryout_title, student_name, score in rows
        ],
    }
