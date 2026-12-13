"""Pelacakan & penegakan kuota generate AI harian (Mode Hibrida BYOK + default kuota 0)."""

from datetime import date

import ai_providers
from database import utc_now
from fastapi import HTTPException, status
from models import AiUsageLog, Organization, User
from sqlalchemy import func
from sqlalchemy.orm import Session
from tenant_scope import get_user_org_id, is_super_admin

# Mode Hibrida default kuota 0: organisasi baru wajib memakai API Key AI pribadi
# per user (BYOK), kecuali Super Admin memberi jatah `ai_daily_limit > 0`.
DEFAULT_ORG_AI_DAILY_LIMIT = 0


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
) -> str:
    """Resolusi AI Mode Hibrida:
    1. Jika user punya konfigurasi AI pribadi (BYOK) yang siap -> pakai AI pribadi
       (disimpan di `db.info["ai_config_override"]`), TANPA memotong kuota platform.
    2. Jika tidak punya BYOK dan Super Admin -> pakai AI global platform (bebas kuota).
    3. Jika tidak punya BYOK dan non-Super Admin -> cek `org.ai_daily_limit`
       (default 0). Jika 0 -> 403 arahkan ke Profil; jika habis -> 429; jika masih
       tersedia -> catat `t_ai_usage_log` dan pakai AI global platform.
    """
    user_ai = ai_providers.get_user_ai_config(db, user.id)
    if user_ai and user_ai.get("configured"):
        db.info["ai_config_override"] = user_ai
        return "USER_BYOK"

    db.info.pop("ai_config_override", None)

    if is_super_admin(user):
        return "PLATFORM_GLOBAL"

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
    if limit <= 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Anda belum mengatur API Key AI pribadi dan organisasi belum memiliki kuota AI platform. "
                "Buka halaman Profil -> Konfigurasi AI Saya untuk menambahkan API Key Anda sendiri."
            ),
        )

    today = utc_now().date()
    used = get_org_ai_usage_today(db, org_id, today)

    if used + units > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Kuota AI harian organisasi ({limit}/hari) telah tercapai. "
                "Tambahkan API Key AI pribadi di halaman Profil agar dapat terus memakai fitur AI."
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
    return "PLATFORM_QUOTA"
