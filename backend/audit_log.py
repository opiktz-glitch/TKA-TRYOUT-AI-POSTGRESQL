import logging

from models import AuditLog, User
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def record_audit_log(
    db: Session,
    user: User | None,
    action: str,
    target_type: str | None = None,
    target_id: str | int | None = None,
    detail: str | None = None,
) -> None:
    """Catat aktivitas penting Admin/Guru secara aman tanpa menggagalkan aksi utama."""
    try:
        with db.begin_nested():
            entry = AuditLog(
                actor_id=user.id if user else None,
                actor_username=user.username if user else "system",
                actor_role=str(user.role) if user and user.role else None,
                action=action[:80],
                target_type=target_type[:60] if target_type else None,
                target_id=str(target_id)[:64] if target_id is not None else None,
                detail=detail,
            )
            db.add(entry)
            db.flush()
    except Exception as exc:
        logger.warning("Gagal mencatat audit log (%s): %s", action, exc)
