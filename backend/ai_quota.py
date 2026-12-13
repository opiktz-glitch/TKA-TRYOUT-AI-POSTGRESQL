"""Pelacakan & penegakan kuota generate AI harian per organisasi (t_ai_usage_log)."""

from datetime import date

from database import utc_now
from fastapi import HTTPException, status
from models import AiUsageLog, Organization, User
from sqlalchemy import func
from sqlalchemy.orm import Session
from tenant_scope import get_user_org_id, is_super_admin

DEFAULT_ORG_AI_DAILY_LIMIT = 50


def get_org_ai_usage_today(db: Session, org_id: int, today: date | None = None) -> int:
    target_date = today or utc_now().date()
    return (
        db.query(func.coalesce(func.sum(AiUsageLog.count), 0))
        .filter(
            AiUsageLog.organization_id == org_id,
            AiUsageLog.usage_date == target_date,
        )
        .scalar()
        or 0
    )


def enforce_ai_daily_quota(
    db: Session,
    user: User,
    action: str = "GENERATE",
    units: int = 1,
) -> None:
    """Pastikan organisasi belum melampaui `ai_daily_limit`, lalu catat pemakaian."""
    if is_super_admin(user):
        return

    org_id = get_user_org_id(user)
    if not org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun belum terhubung ke organisasi yang valid.",
        )

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organisasi tidak ditemukan.")

    limit = (
        org.ai_daily_limit
        if org.ai_daily_limit is not None
        else DEFAULT_ORG_AI_DAILY_LIMIT
    )
    today = utc_now().date()
    used = get_org_ai_usage_today(db, org_id, today)

    if used + units > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Kuota AI harian organisasi ({limit}/hari) telah tercapai. "
                "Hubungi pengelola platform untuk penyesuaian kuota."
            ),
        )

    db.add(
        AiUsageLog(
            organization_id=org_id,
            user_id=user.id,
            action=action,
            usage_date=today,
            count=units,
        )
    )
    db.commit()
