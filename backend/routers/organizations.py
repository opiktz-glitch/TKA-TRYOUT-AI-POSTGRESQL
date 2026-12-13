"""Router multi-tenant untuk organisasi, pengajuan, kode gabung, undangan, dan anggota."""

from datetime import datetime, timedelta
import re
import secrets

import config
from ai_quota import get_org_ai_usage_today
from audit_log import record_audit_log
from auth import (
    bump_token_version,
    end_session,
    generate_raw_token,
    hash_password,
    hash_token,
    revoke_all_refresh_tokens,
)
from database import get_db, utc_now
from dependencies import get_current_user, require_role
from email_service import send_email
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from models import (
    JoinRequest,
    OrgApplication,
    OrgInvite,
    Organization,
    Student,
    Teacher,
    User,
)
from pydantic import BaseModel, Field
from roles import Role
from sqlalchemy import func
from sqlalchemy.orm import Session
from tenant_scope import (
    get_user_org_id,
    is_super_admin,
    require_super_admin,
    require_verified_email,
)
from turnstile import verify_turnstile_token
from client_ip import get_client_ip

router = APIRouter(tags=["Organizations"])

ALLOWED_ORG_TYPES = {"SCHOOL", "INDIVIDUAL", "PUBLIC"}
ALLOWED_JOIN_POLICIES = {"APPROVAL", "AUTO", "CLOSED"}
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_join_rate_buckets: dict[str, list[datetime]] = {}


def _enforce_join_rate_limit(key: str, max_hits: int = 10, window_minutes: int = 15) -> None:
    cutoff = utc_now() - timedelta(minutes=window_minutes)
    hits = [t for t in _join_rate_buckets.get(key, []) if t > cutoff]
    if len(hits) >= max_hits:
        _join_rate_buckets[key] = hits
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak percobaan kode gabung. Coba lagi nanti.",
        )
    hits.append(utc_now())
    _join_rate_buckets[key] = hits


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return (slug[:64] or "organisasi").strip("-")


def _unique_slug(db: Session, desired: str) -> str:
    base = _slugify(desired)
    candidate = base
    for idx in range(1, 50):
        if not db.query(Organization.id).filter(Organization.slug == candidate).first():
            return candidate
        candidate = f"{base[:56]}-{idx}"
    return f"{base[:48]}-{secrets.token_hex(3)}"


def _generate_join_code(db: Session) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
        if not db.query(Organization.id).filter(Organization.join_code == code).first():
            return code
    return secrets.token_hex(4).upper()


def _get_platform_org(db: Session) -> Organization:
    org = db.query(Organization).filter(Organization.slug == "platform").first()
    if not org:
        raise HTTPException(status_code=503, detail="Organisasi Platform belum tersedia.")
    return org


def _ensure_teacher_profile(db: Session, user: User, org_name: str) -> None:
    existing = db.query(Teacher.id).filter(Teacher.user_id == user.id).first()
    if existing:
        return
    db.add(
        Teacher(
            user_id=user.id,
            teacher_code=f"GRU-{user.id:06d}",
            full_name=user.full_name or user.username,
            school_name=org_name,
        )
    )


def _ensure_student_profile(db: Session, user: User, org_name: str) -> None:
    existing = db.query(Student.id).filter(Student.user_id == user.id).first()
    if existing:
        return
    db.add(
        Student(
            user_id=user.id,
            student_code=f"SIS-{user.id:06d}",
            full_name=user.full_name or user.username,
            school_name=org_name,
        )
    )


def _count_active_org_admins(db: Session, org_id: int) -> int:
    return (
        db.query(func.count(User.id))
        .filter(
            User.organization_id == org_id,
            User.role == Role.ADMIN,
            User.is_active.is_(True),
        )
        .scalar()
        or 0
    )


def _serialize_org(org: Organization, member_count: int | None = None) -> dict:
    data = {
        "id": org.id,
        "slug": org.slug,
        "name": org.name,
        "org_type": org.org_type,
        "join_code": org.join_code,
        "join_policy": org.join_policy,
        "allow_public_content": org.allow_public_content,
        "allow_content_sharing": org.allow_content_sharing,
        "ai_daily_limit": org.ai_daily_limit,
        "plan": org.plan,
        "is_active": org.is_active,
        "created_at": org.created_at,
    }
    if member_count is not None:
        data["member_count"] = member_count
    return data


# =========================================================
# SCHEMAS
# =========================================================


class OrgCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    org_type: str = Field(default="SCHOOL")
    slug: str | None = Field(default=None, max_length=80)
    join_policy: str = Field(default="APPROVAL")
    allow_public_content: bool = True
    allow_content_sharing: bool = False
    ai_daily_limit: int | None = Field(default=None, ge=0)
    plan: str = Field(default="FREE", max_length=30)


class OrgUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    is_active: bool | None = None
    join_policy: str | None = None
    allow_public_content: bool | None = None
    allow_content_sharing: bool | None = None
    ai_daily_limit: int | None = Field(default=None, ge=0)
    plan: str | None = Field(default=None, max_length=30)


class OrgMineUpdateRequest(BaseModel):
    join_policy: str | None = None
    allow_public_content: bool | None = None


class OrgApplicationCreateRequest(BaseModel):
    org_name: str = Field(..., min_length=3, max_length=150)
    org_type: str = Field(default="SCHOOL")
    desired_slug: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=100)
    whatsapp: str | None = Field(default=None, max_length=30)
    estimated_members: int | None = Field(default=None, ge=1, le=100000)
    note: str | None = Field(default=None, max_length=1000)
    confirm_min_age_18: bool = False
    turnstile_token: str | None = None


class OrgApplicationUpdateRequest(BaseModel):
    org_name: str | None = Field(default=None, min_length=3, max_length=150)
    org_type: str | None = None
    desired_slug: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=100)
    whatsapp: str | None = Field(default=None, max_length=30)
    estimated_members: int | None = Field(default=None, ge=1, le=100000)
    note: str | None = Field(default=None, max_length=1000)


class RejectReasonRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class JoinOrganizationRequest(BaseModel):
    join_code: str = Field(..., min_length=4, max_length=32)
    note: str | None = Field(default=None, max_length=300)


class InviteCreateRequest(BaseModel):
    role: str = Field(default=Role.SISWA)
    invited_email: str | None = Field(default=None, max_length=255)
    max_uses: int = Field(default=1, ge=1, le=500)
    expires_hours: int = Field(default=72, ge=1, le=720)


class InviteAcceptRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)


class MemberUpdateRequest(BaseModel):
    role: str | None = None
    is_active: bool | None = None


class MemberResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=128)


# =========================================================
# SUPER ADMIN — KELOLA ORGANISASI
# =========================================================


@router.get("/api/organizations")
def list_organizations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    counts = dict(
        db.query(User.organization_id, func.count(User.id))
        .group_by(User.organization_id)
        .all()
    )
    orgs = db.query(Organization).order_by(Organization.id.asc()).all()
    return [_serialize_org(o, counts.get(o.id, 0)) for o in orgs]


@router.post("/api/organizations")
def create_organization(
    payload: OrgCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    org_type = payload.org_type.strip().upper()
    if org_type not in ALLOWED_ORG_TYPES:
        raise HTTPException(status_code=400, detail="Jenis organisasi tidak valid.")
    join_policy = payload.join_policy.strip().upper()
    if join_policy not in ALLOWED_JOIN_POLICIES:
        raise HTTPException(status_code=400, detail="Kebijakan gabung tidak valid.")

    org = Organization(
        slug=_unique_slug(db, payload.slug or payload.name),
        name=payload.name.strip(),
        org_type=org_type,
        join_code=_generate_join_code(db),
        join_policy=join_policy,
        allow_public_content=payload.allow_public_content,
        allow_content_sharing=payload.allow_content_sharing,
        ai_daily_limit=payload.ai_daily_limit,
        plan=payload.plan.strip().upper() or "FREE",
        is_active=True,
        created_by=current_user.id,
    )
    db.add(org)
    db.flush()
    record_audit_log(
        db,
        current_user,
        "CREATE_ORGANIZATION",
        target_type="organization",
        target_id=org.id,
        detail=f"Membuat organisasi {org.name} ({org.slug})",
    )
    db.commit()
    db.refresh(org)
    return _serialize_org(org, 0)


@router.patch("/api/organizations/{org_id}")
def update_organization(
    org_id: int,
    payload: OrgUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    if org.org_type == "PLATFORM" and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Organisasi Platform tidak boleh dinonaktifkan.")

    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.is_active is not None:
        org.is_active = payload.is_active
    if payload.join_policy is not None:
        jp = payload.join_policy.strip().upper()
        if jp not in ALLOWED_JOIN_POLICIES:
            raise HTTPException(status_code=400, detail="Kebijakan gabung tidak valid.")
        org.join_policy = jp
    if payload.allow_public_content is not None:
        org.allow_public_content = payload.allow_public_content
    if payload.allow_content_sharing is not None:
        org.allow_content_sharing = payload.allow_content_sharing
    if payload.ai_daily_limit is not None:
        org.ai_daily_limit = payload.ai_daily_limit
    if payload.plan is not None:
        org.plan = payload.plan.strip().upper() or org.plan

    record_audit_log(
        db,
        current_user,
        "UPDATE_ORGANIZATION",
        target_type="organization",
        target_id=org.id,
        detail=f"Memperbarui organisasi {org.name}",
    )
    db.commit()
    db.refresh(org)
    return _serialize_org(org)


@router.post("/api/organizations/{org_id}/rotate-code")
def rotate_org_code_super(
    org_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    org.join_code = _generate_join_code(db)
    record_audit_log(
        db,
        current_user,
        "ROTATE_ORG_JOIN_CODE",
        target_type="organization",
        target_id=org.id,
        detail=f"Rotasi kode gabung {org.name}",
    )
    db.commit()
    db.refresh(org)
    return _serialize_org(org)


# =========================================================
# ADMIN ORGANISASI — ORGANISASI SENDIRI & KEANGGOTAAN
# =========================================================


@router.get("/api/organizations/mine")
def get_my_organization(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU, Role.SISWA)),
):
    org_id = get_user_org_id(current_user)
    if not org_id:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    data = _serialize_org(org)
    data["ai_used_today"] = get_org_ai_usage_today(db, org.id)
    if current_user.role == Role.SISWA:
        data.pop("join_code", None)
    return data


@router.patch("/api/organizations/mine")
def update_my_organization(
    payload: OrgMineUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    if payload.join_policy is not None:
        jp = payload.join_policy.strip().upper()
        if jp not in ALLOWED_JOIN_POLICIES:
            raise HTTPException(status_code=400, detail="Kebijakan gabung tidak valid.")
        org.join_policy = jp
    if payload.allow_public_content is not None:
        org.allow_public_content = payload.allow_public_content
    record_audit_log(
        db,
        current_user,
        "UPDATE_MY_ORGANIZATION",
        target_type="organization",
        target_id=org.id,
        detail="Memperbarui kebijakan organisasi",
    )
    db.commit()
    db.refresh(org)
    return _serialize_org(org)


@router.post("/api/organizations/mine/rotate-code")
def rotate_my_organization_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")
    org.join_code = _generate_join_code(db)
    record_audit_log(
        db,
        current_user,
        "ROTATE_ORG_JOIN_CODE",
        target_type="organization",
        target_id=org.id,
        detail="Admin organisasi merotasi kode gabung",
    )
    db.commit()
    db.refresh(org)
    return _serialize_org(org)


# =========================================================
# PENGAJUAN ORGANISASI (PENGGUNA UMUM -> MODERASI SUPER ADMIN)
# =========================================================


@router.post("/api/org-applications")
async def submit_org_application(
    payload: OrgApplicationCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_verified_email),
):
    if current_user.role == Role.DEMO_VIEWER:
        raise HTTPException(status_code=403, detail="Mode demo tidak diizinkan mengajukan organisasi.")

    if not payload.confirm_min_age_18:
        raise HTTPException(
            status_code=400,
            detail="Pengajuan organisasi hanya dapat dilakukan oleh penanggung jawab berusia minimal 18 tahun.",
        )

    platform_org = _get_platform_org(db)
    if current_user.organization_id != platform_org.id:
        raise HTTPException(
            status_code=400,
            detail="Anda harus keluar dari organisasi saat ini sebelum mengajukan organisasi baru.",
        )

    await verify_turnstile_token(
        payload.turnstile_token,
        request.client.host if request.client else None,
    )

    org_type = payload.org_type.strip().upper()
    if org_type not in ALLOWED_ORG_TYPES:
        raise HTTPException(status_code=400, detail="Jenis organisasi tidak valid.")

    pending = (
        db.query(OrgApplication.id)
        .filter(
            OrgApplication.applicant_user_id == current_user.id,
            OrgApplication.status == "PENDING",
        )
        .first()
    )
    if pending:
        raise HTTPException(
            status_code=400,
            detail="Anda masih memiliki pengajuan organisasi yang sedang menunggu tinjauan.",
        )

    desired_slug = _slugify(payload.desired_slug or payload.org_name)
    similar = (
        db.query(Organization.name, Organization.slug)
        .filter(
            (func.lower(Organization.name).ilike(f"%{payload.org_name.strip().lower()}%"))
            | (Organization.slug == desired_slug)
        )
        .limit(3)
        .all()
    )

    app_row = OrgApplication(
        applicant_user_id=current_user.id,
        org_name=payload.org_name.strip(),
        org_type=org_type,
        desired_slug=desired_slug,
        city=(payload.city or "").strip() or None,
        whatsapp=(payload.whatsapp or "").strip() or None,
        estimated_members=payload.estimated_members,
        note=(payload.note or "").strip() or None,
        status="PENDING",
    )
    db.add(app_row)
    db.flush()
    record_audit_log(
        db,
        current_user,
        "SUBMIT_ORG_APPLICATION",
        target_type="org_application",
        target_id=app_row.id,
        detail=f"Mengajukan organisasi {app_row.org_name}",
    )

    super_admin_emails = [
        row[0].strip().lower()
        for row in (
            db.query(User.email)
            .filter(
                User.is_super_admin.is_(True),
                User.is_active.is_(True),
                User.email.isnot(None),
            )
            .all()
        )
        if row[0] and row[0].strip()
    ]
    if not super_admin_emails and config.SMTP_USER:
        super_admin_emails = [config.SMTP_USER.strip().lower()]

    for admin_email in dict.fromkeys(super_admin_emails):
        send_email(
            db,
            admin_email,
            "ORG_APP_SUBMITTED",
            {
                "org_name": app_row.org_name,
                "applicant_name": current_user.full_name or current_user.username,
                "applicant_email": current_user.email or "-",
                "city": app_row.city or "-",
                "whatsapp": app_row.whatsapp or "-",
                "action_url": f"{config.APP_BASE_URL}/organizations",
            },
        )

    db.commit()
    db.refresh(app_row)

    return {
        "id": app_row.id,
        "status": app_row.status,
        "org_name": app_row.org_name,
        "similar_warning": [
            {"name": name, "slug": slug} for name, slug in similar
        ],
    }


@router.get("/api/org-applications/mine")
def list_my_org_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == Role.DEMO_VIEWER:
        raise HTTPException(status_code=403, detail="Akses ditolak.")
    rows = (
        db.query(OrgApplication)
        .filter(OrgApplication.applicant_user_id == current_user.id)
        .order_by(OrgApplication.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "org_name": r.org_name,
            "org_type": r.org_type,
            "desired_slug": r.desired_slug,
            "city": r.city,
            "whatsapp": r.whatsapp,
            "estimated_members": r.estimated_members,
            "note": r.note,
            "status": r.status,
            "reject_reason": r.reject_reason,
            "created_org_id": r.created_org_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.patch("/api/org-applications/{app_id}")
def update_my_org_application(
    app_id: int,
    payload: OrgApplicationUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app_row = (
        db.query(OrgApplication)
        .filter(
            OrgApplication.id == app_id,
            OrgApplication.applicant_user_id == current_user.id,
        )
        .first()
    )
    if not app_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if app_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Hanya pengajuan PENDING yang dapat diubah.")

    if payload.org_name is not None:
        app_row.org_name = payload.org_name.strip()
    if payload.org_type is not None:
        ot = payload.org_type.strip().upper()
        if ot not in ALLOWED_ORG_TYPES:
            raise HTTPException(status_code=400, detail="Jenis organisasi tidak valid.")
        app_row.org_type = ot
    if payload.desired_slug is not None:
        app_row.desired_slug = _slugify(payload.desired_slug)
    if payload.city is not None:
        app_row.city = payload.city.strip() or None
    if payload.whatsapp is not None:
        app_row.whatsapp = payload.whatsapp.strip() or None
    if payload.estimated_members is not None:
        app_row.estimated_members = payload.estimated_members
    if payload.note is not None:
        app_row.note = payload.note.strip() or None

    db.commit()
    return {"success": True, "id": app_row.id, "status": app_row.status}


@router.post("/api/org-applications/{app_id}/cancel")
def cancel_my_org_application(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app_row = (
        db.query(OrgApplication)
        .filter(
            OrgApplication.id == app_id,
            OrgApplication.applicant_user_id == current_user.id,
        )
        .first()
    )
    if not app_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if app_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Hanya pengajuan PENDING yang dapat dibatalkan.")
    app_row.status = "CANCELLED"
    db.commit()
    return {"success": True, "status": app_row.status}


@router.get("/api/moderation/org-applications")
def list_org_applications_moderation(
    status: str | None = Query(default="PENDING"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    query = db.query(OrgApplication, User).join(
        User, User.id == OrgApplication.applicant_user_id
    )
    if status and status.strip().upper() != "ALL":
        query = query.filter(OrgApplication.status == status.strip().upper())
    rows = query.order_by(OrgApplication.created_at.asc()).all()
    now = utc_now()
    return [
        {
            "id": app_row.id,
            "org_name": app_row.org_name,
            "org_type": app_row.org_type,
            "desired_slug": app_row.desired_slug,
            "city": app_row.city,
            "whatsapp": app_row.whatsapp,
            "estimated_members": app_row.estimated_members,
            "note": app_row.note,
            "status": app_row.status,
            "reject_reason": app_row.reject_reason,
            "created_org_id": app_row.created_org_id,
            "created_at": app_row.created_at,
            "is_stale_pending": (
                app_row.status == "PENDING"
                and (now - app_row.created_at) > timedelta(days=3)
            ),
            "applicant": {
                "id": applicant.id,
                "full_name": applicant.full_name,
                "email": applicant.email,
            },
        }
        for app_row, applicant in rows
    ]


@router.post("/api/moderation/org-applications/{app_id}/approve")
def approve_org_application(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    app_row = (
        db.query(OrgApplication)
        .filter(OrgApplication.id == app_id)
        .with_for_update()
        .first()
    )
    if not app_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if app_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Pengajuan sudah diproses sebelumnya.")

    applicant = db.query(User).filter(User.id == app_row.applicant_user_id).first()
    if not applicant or not applicant.is_active:
        raise HTTPException(status_code=400, detail="Akun pemohon tidak aktif atau hilang.")

    org = Organization(
        slug=_unique_slug(db, app_row.desired_slug or app_row.org_name),
        name=app_row.org_name,
        org_type=app_row.org_type,
        join_code=_generate_join_code(db),
        join_policy="APPROVAL",
        allow_public_content=True,
        allow_content_sharing=False,
        is_active=True,
        created_by=applicant.id,
    )
    db.add(org)
    db.flush()

    applicant.organization_id = org.id
    applicant.role = Role.ADMIN
    applicant.org_role = "ORG_ADMIN"
    end_session(applicant)
    bump_token_version(applicant)
    revoke_all_refresh_tokens(db, applicant.id)

    now = utc_now()
    app_row.status = "APPROVED"
    app_row.reviewed_by = current_user.id
    app_row.reviewed_at = now
    app_row.created_org_id = org.id

    if applicant.email:
        send_email(
            db,
            applicant.email,
            "ORG_APPLICATION_APPROVED",
            {
                "full_name": applicant.full_name or applicant.username,
                "org_name": org.name,
                "join_code": org.join_code,
                "action_url": f"{config.APP_BASE_URL}/login",
            },
        )

    record_audit_log(
        db,
        current_user,
        "APPROVE_ORG_APPLICATION",
        target_type="organization",
        target_id=org.id,
        detail=f"Menyetujui pengajuan {org.name} (pemohon #{applicant.id})",
    )
    db.commit()
    return {
        "success": True,
        "organization_id": org.id,
        "join_code": org.join_code,
    }


@router.post("/api/moderation/org-applications/{app_id}/reject")
def reject_org_application(
    app_id: int,
    payload: RejectReasonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin),
):
    app_row = (
        db.query(OrgApplication)
        .filter(OrgApplication.id == app_id)
        .with_for_update()
        .first()
    )
    if not app_row:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan.")
    if app_row.status != "PENDING":
        raise HTTPException(status_code=400, detail="Pengajuan sudah diproses sebelumnya.")

    reason = payload.reason.strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Alasan penolakan wajib diisi.")

    app_row.status = "REJECTED"
    app_row.reject_reason = reason
    app_row.reviewed_by = current_user.id
    app_row.reviewed_at = utc_now()

    applicant = db.query(User).filter(User.id == app_row.applicant_user_id).first()
    if applicant and applicant.email:
        send_email(
            db,
            applicant.email,
            "ORG_APPLICATION_REJECTED",
            {
                "full_name": applicant.full_name or applicant.username,
                "org_name": app_row.org_name,
                "reason": reason,
            },
        )

    record_audit_log(
        db,
        current_user,
        "REJECT_ORG_APPLICATION",
        target_type="org_application",
        target_id=app_row.id,
        detail=f"Menolak pengajuan {app_row.org_name}: {reason}",
    )
    db.commit()
    return {"success": True, "status": app_row.status}


# =========================================================
# KODE GABUNG, KELUAR ORGANISASI, & PERMINTAAN GABUNG
# =========================================================


@router.post("/api/student/join-organization")
def join_organization_by_code(
    payload: JoinOrganizationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA)),
):
    client_ip = get_client_ip(request)
    _enforce_join_rate_limit(f"join:u:{current_user.id}")
    _enforce_join_rate_limit(f"join:ip:{client_ip}", max_hits=20)

    platform_org = _get_platform_org(db)
    if current_user.organization_id != platform_org.id:
        raise HTTPException(
            status_code=400,
            detail="Anda harus keluar dari organisasi saat ini terlebih dahulu.",
        )

    pending = (
        db.query(JoinRequest.id)
        .filter(
            JoinRequest.user_id == current_user.id,
            JoinRequest.status == "PENDING",
        )
        .first()
    )
    if pending:
        raise HTTPException(
            status_code=400,
            detail="Anda masih memiliki permintaan gabung yang menunggu persetujuan.",
        )

    code = payload.join_code.strip().upper()
    org = (
        db.query(Organization)
        .filter(
            func.upper(Organization.join_code) == code,
            Organization.is_active.is_(True),
        )
        .first()
    )
    if not org or org.join_policy == "CLOSED":
        raise HTTPException(
            status_code=400,
            detail="Kode gabung tidak valid atau organisasi tidak menerima anggota baru.",
        )

    if org.join_policy == "AUTO":
        current_user.organization_id = org.id
        end_session(current_user)
        bump_token_version(current_user)
        revoke_all_refresh_tokens(db, current_user.id)
        _ensure_student_profile(db, current_user, org.name)
        record_audit_log(
            db,
            current_user,
            "JOIN_ORG_AUTO",
            target_type="organization",
            target_id=org.id,
            detail=f"Bergabung otomatis ke {org.name}",
        )
        db.commit()
        return {
            "success": True,
            "status": "JOINED",
            "organization_id": org.id,
            "organization_name": org.name,
        }

    jr = JoinRequest(
        user_id=current_user.id,
        organization_id=org.id,
        requested_role=Role.SISWA,
        status="PENDING",
        note=(payload.note or "").strip() or None,
    )
    db.add(jr)
    db.flush()
    record_audit_log(
        db,
        current_user,
        "REQUEST_JOIN_ORG",
        target_type="join_request",
        target_id=jr.id,
        detail=f"Mengajukan gabung ke {org.name}",
    )
    db.commit()
    return {
        "success": True,
        "status": "PENDING",
        "join_request_id": jr.id,
        "organization_name": org.name,
    }


@router.post("/api/student/leave-organization")
def leave_organization(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == Role.DEMO_VIEWER or is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Akun ini tidak dapat keluar organisasi.")

    platform_org = _get_platform_org(db)
    if current_user.organization_id == platform_org.id:
        raise HTTPException(status_code=400, detail="Anda saat ini tidak tergabung di organisasi sekolah.")

    if (
        current_user.role == Role.ADMIN
        and _count_active_org_admins(db, current_user.organization_id) <= 1
    ):
        raise HTTPException(
            status_code=400,
            detail="Admin terakhir organisasi tidak dapat keluar sebelum menunjuk admin pengganti.",
        )

    old_org_id = current_user.organization_id
    current_user.organization_id = platform_org.id
    current_user.role = Role.SISWA
    current_user.org_role = None
    end_session(current_user)
    bump_token_version(current_user)
    revoke_all_refresh_tokens(db, current_user.id)
    _ensure_student_profile(db, current_user, "Umum")

    record_audit_log(
        db,
        current_user,
        "LEAVE_ORGANIZATION",
        target_type="organization",
        target_id=old_org_id,
        detail="Keluar dari organisasi dan kembali ke akun umum Platform",
    )
    db.commit()
    return {"success": True, "organization_id": platform_org.id}


@router.post("/api/student/join-requests/{req_id}/cancel")
def cancel_join_request(
    req_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA)),
):
    jr = (
        db.query(JoinRequest)
        .filter(JoinRequest.id == req_id, JoinRequest.user_id == current_user.id)
        .first()
    )
    if not jr:
        raise HTTPException(status_code=404, detail="Permintaan gabung tidak ditemukan.")
    if jr.status != "PENDING":
        raise HTTPException(status_code=400, detail="Hanya permintaan PENDING yang dapat dibatalkan.")
    jr.status = "CANCELLED"
    db.commit()
    return {"success": True, "status": jr.status}


@router.get("/api/org/join-requests")
def list_org_join_requests(
    status: str | None = Query(default="PENDING"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    org_id = get_user_org_id(current_user)
    query = (
        db.query(JoinRequest, User)
        .join(User, User.id == JoinRequest.user_id)
        .filter(JoinRequest.organization_id == org_id)
    )
    if status and status.strip().upper() != "ALL":
        query = query.filter(JoinRequest.status == status.strip().upper())
    rows = query.order_by(JoinRequest.created_at.asc()).all()
    return [
        {
            "id": jr.id,
            "user_id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "username": u.username,
            "requested_role": jr.requested_role,
            "status": jr.status,
            "note": jr.note,
            "created_at": jr.created_at,
        }
        for jr, u in rows
    ]


@router.post("/api/org/join-requests/{req_id}/approve")
def approve_join_request(
    req_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    org_id = get_user_org_id(current_user)
    jr = (
        db.query(JoinRequest)
        .filter(JoinRequest.id == req_id, JoinRequest.organization_id == org_id)
        .with_for_update()
        .first()
    )
    if not jr:
        raise HTTPException(status_code=404, detail="Permintaan gabung tidak ditemukan.")
    if jr.status != "PENDING":
        raise HTTPException(status_code=400, detail="Permintaan sudah diproses.")

    user = db.query(User).filter(User.id == jr.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Akun pemohon tidak aktif.")

    org = db.query(Organization).filter(Organization.id == org_id).first()
    user.organization_id = org_id
    end_session(user)
    bump_token_version(user)
    revoke_all_refresh_tokens(db, user.id)
    _ensure_student_profile(db, user, org.name if org else "Sekolah")

    jr.status = "APPROVED"
    jr.reviewed_by = current_user.id
    jr.reviewed_at = utc_now()

    record_audit_log(
        db,
        current_user,
        "APPROVE_JOIN_REQUEST",
        target_type="join_request",
        target_id=jr.id,
        detail=f"Menyetujui anggota #{user.id} bergabung",
    )
    db.commit()
    return {"success": True, "status": "APPROVED"}


@router.post("/api/org/join-requests/{req_id}/reject")
def reject_join_request(
    req_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.GURU)),
):
    org_id = get_user_org_id(current_user)
    jr = (
        db.query(JoinRequest)
        .filter(JoinRequest.id == req_id, JoinRequest.organization_id == org_id)
        .with_for_update()
        .first()
    )
    if not jr:
        raise HTTPException(status_code=404, detail="Permintaan gabung tidak ditemukan.")
    if jr.status != "PENDING":
        raise HTTPException(status_code=400, detail="Permintaan sudah diproses.")

    jr.status = "REJECTED"
    jr.reviewed_by = current_user.id
    jr.reviewed_at = utc_now()
    record_audit_log(
        db,
        current_user,
        "REJECT_JOIN_REQUEST",
        target_type="join_request",
        target_id=jr.id,
        detail=f"Menolak permintaan gabung #{jr.user_id}",
    )
    db.commit()
    return {"success": True, "status": "REJECTED"}


# =========================================================
# UNDANGAN ORGANISASI (SISWA & GURU)
# =========================================================


@router.get("/api/org/invites")
def list_org_invites(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    rows = (
        db.query(OrgInvite)
        .filter(OrgInvite.organization_id == org_id)
        .order_by(OrgInvite.created_at.desc())
        .all()
    )
    return [
        {
            "id": inv.id,
            "role": inv.role,
            "invited_email": inv.invited_email,
            "max_uses": inv.max_uses,
            "used_count": inv.used_count,
            "expires_at": inv.expires_at,
            "revoked_at": inv.revoked_at,
            "created_at": inv.created_at,
        }
        for inv in rows
    ]


@router.post("/api/org/invites")
def create_org_invite(
    payload: InviteCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    role = payload.role.strip().upper()
    if role not in (Role.SISWA, Role.GURU):
        raise HTTPException(
            status_code=400,
            detail="Undangan hanya mendukung peran SISWA atau GURU. Peran ADMIN hanya lewat pengangkatan.",
        )

    invited_email = (payload.invited_email or "").strip().lower() or None
    max_uses = payload.max_uses
    if role == Role.GURU:
        if not invited_email:
            raise HTTPException(
                status_code=400,
                detail="Undangan khusus GURU wajib mencantumkan email penerima.",
            )
        max_uses = 1

    org_id = get_user_org_id(current_user)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")

    raw_token = generate_raw_token()
    inv = OrgInvite(
        organization_id=org.id,
        token_hash=hash_token(raw_token),
        role=role,
        invited_email=invited_email,
        max_uses=max_uses,
        expires_at=utc_now() + timedelta(hours=payload.expires_hours),
        created_by=current_user.id,
    )
    db.add(inv)
    db.flush()

    invite_url = f"{config.APP_BASE_URL}/terima-undangan?token={raw_token}"
    if invited_email:
        send_email(
            db,
            invited_email,
            "ORG_INVITE",
            {
                "full_name": invited_email,
                "org_name": org.name,
                "role": role,
                "action_url": invite_url,
            },
        )

    record_audit_log(
        db,
        current_user,
        "CREATE_ORG_INVITE",
        target_type="org_invite",
        target_id=inv.id,
        detail=f"Membuat undangan {role} ({invited_email or 'terbuka'})",
    )
    db.commit()

    return {
        "id": inv.id,
        "role": inv.role,
        "invited_email": inv.invited_email,
        "max_uses": inv.max_uses,
        "expires_at": inv.expires_at,
        "invite_token": raw_token,
        "invite_url": invite_url,
    }


@router.delete("/api/org/invites/{invite_id}")
def revoke_org_invite(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    inv = (
        db.query(OrgInvite)
        .filter(OrgInvite.id == invite_id, OrgInvite.organization_id == org_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Undangan tidak ditemukan.")
    inv.revoked_at = utc_now()
    db.commit()
    return {"success": True}


@router.post("/api/invites/accept")
def accept_org_invite(
    payload: InviteAcceptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == Role.DEMO_VIEWER or is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Akun ini tidak dapat menerima undangan organisasi.")

    now = utc_now()
    inv = (
        db.query(OrgInvite)
        .filter(OrgInvite.token_hash == hash_token(payload.token.strip()))
        .with_for_update()
        .first()
    )
    if (
        not inv
        or inv.revoked_at is not None
        or inv.expires_at < now
        or inv.used_count >= inv.max_uses
    ):
        raise HTTPException(status_code=400, detail="Undangan tidak valid, dicabut, atau sudah kedaluwarsa.")

    org = db.query(Organization).filter(Organization.id == inv.organization_id).first()
    if not org or not org.is_active:
        raise HTTPException(status_code=400, detail="Organisasi undangan tidak aktif.")

    if inv.invited_email:
        if not current_user.email or current_user.email.strip().lower() != inv.invited_email.lower():
            raise HTTPException(
                status_code=403,
                detail="Undangan ini ditujukan untuk alamat email yang berbeda.",
            )

    if inv.role == Role.GURU:
        require_verified_email(current_user)

    current_user.organization_id = org.id
    current_user.role = inv.role
    current_user.org_role = inv.role
    inv.used_count += 1
    end_session(current_user)
    bump_token_version(current_user)
    revoke_all_refresh_tokens(db, current_user.id)

    if inv.role == Role.GURU:
        _ensure_teacher_profile(db, current_user, org.name)
    else:
        _ensure_student_profile(db, current_user, org.name)

    record_audit_log(
        db,
        current_user,
        "ACCEPT_ORG_INVITE",
        target_type="org_invite",
        target_id=inv.id,
        detail=f"Menerima undangan {inv.role} ke {org.name}",
    )
    db.commit()
    return {
        "success": True,
        "organization_id": org.id,
        "organization_name": org.name,
        "role": inv.role,
    }


# =========================================================
# MANAJEMEN ANGGOTA ORGANISASI
# =========================================================


@router.get("/api/org/members")
def list_org_members(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    users = (
        db.query(User)
        .filter(User.organization_id == org_id)
        .order_by(User.id.asc())
        .all()
    )
    return [
        {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name,
            "email": u.email,
            "email_verified": bool(u.email_verified_at is not None),
            "role": u.role,
            "org_role": u.org_role,
            "is_active": u.is_active,
            "is_super_admin": bool(u.is_super_admin),
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.patch("/api/org/members/{member_id}")
def update_org_member(
    member_id: int,
    payload: MemberUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    member = (
        db.query(User)
        .filter(User.id == member_id, User.organization_id == org_id)
        .with_for_update()
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Anggota tidak ditemukan.")
    if member.is_super_admin and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Tidak dapat mengubah akun Super Admin.")

    org = db.query(Organization).filter(Organization.id == org_id).first()
    org_name = org.name if org else "Sekolah"

    was_admin = member.role == Role.ADMIN and member.is_active
    new_role = payload.role.strip().upper() if payload.role is not None else member.role
    if new_role not in (Role.SISWA, Role.GURU, Role.ADMIN):
        raise HTTPException(status_code=400, detail="Peran anggota tidak valid.")
    new_active = payload.is_active if payload.is_active is not None else member.is_active

    if was_admin and (new_role != Role.ADMIN or not new_active):
        if _count_active_org_admins(db, org_id) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Admin terakhir organisasi tidak dapat diturunkan atau dinonaktifkan.",
            )

    if new_role in (Role.GURU, Role.ADMIN) and new_role != member.role:
        if not member.email or member.email_verified_at is None:
            raise HTTPException(
                status_code=400,
                detail="Anggota wajib memiliki email terverifikasi sebelum diangkat menjadi GURU atau ADMIN.",
            )

    role_changed = new_role != member.role
    status_changed = new_active != member.is_active

    member.role = new_role
    member.org_role = "ORG_ADMIN" if new_role == Role.ADMIN else new_role
    member.is_active = new_active

    if new_role == Role.GURU:
        _ensure_teacher_profile(db, member, org_name)
    elif new_role == Role.SISWA:
        _ensure_student_profile(db, member, org_name)

    if role_changed or status_changed:
        end_session(member)
        bump_token_version(member)
        revoke_all_refresh_tokens(db, member.id)
        record_audit_log(
            db,
            current_user,
            "UPDATE_ORG_MEMBER",
            target_type="user",
            target_id=member.id,
            detail=f"Ubah anggota #{member.id}: role={new_role}, active={new_active}",
        )

    db.commit()
    return {
        "success": True,
        "id": member.id,
        "role": member.role,
        "is_active": member.is_active,
    }


@router.post("/api/org/members/{member_id}/reset-password")
def reset_org_member_password(
    member_id: int,
    payload: MemberResetPasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    org_id = get_user_org_id(current_user)
    member = (
        db.query(User)
        .filter(User.id == member_id, User.organization_id == org_id)
        .with_for_update()
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Anggota tidak ditemukan.")
    if member.is_super_admin and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Tidak dapat mereset akun Super Admin.")

    member.password_hash = hash_password(payload.new_password)
    member.must_change_password = True
    end_session(member)
    bump_token_version(member)
    revoke_all_refresh_tokens(db, member.id)

    record_audit_log(
        db,
        current_user,
        "RESET_MEMBER_PASSWORD",
        target_type="user",
        target_id=member.id,
        detail=f"Reset password anggota #{member.id}",
    )
    db.commit()
    return {"success": True, "message": "Password anggota berhasil direset."}
