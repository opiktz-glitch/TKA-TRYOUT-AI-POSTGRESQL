"""Helper isolasi multi-tenant (lapis aplikasi) untuk TKA TryOut AI.

Semua router yang mengakses data ber-`organization_id` wajib melewati
helper di modul ini agar isolasi antar sekolah/organisasi konsisten,
termasuk perlakuan khusus Super Admin Platform dan guard `DEMO_VIEWER`.
"""

from fastapi import Depends, HTTPException, status
from sqlalchemy import false, or_, text
from sqlalchemy.orm import Session

from dependencies import get_current_user
from models import Organization, User
from roles import Role


def is_super_admin(user: User | None) -> bool:
    if user is None:
        return False
    return bool(getattr(user, "is_super_admin", False)) and user.role == Role.ADMIN


def get_user_org_id(user: User | None) -> int | None:
    if user is None:
        return None
    return getattr(user, "organization_id", None)


def apply_rls_context(db: Session, user: User | None) -> None:
    """Set transaction-local PostgreSQL RLS variables (`app.current_org`, `app.is_super_admin`).

    Juga menyimpan konteks di `db.info["rls_context"]` agar otomatis diterapkan
    ulang oleh event `after_begin` bila endpoint melakukan `db.commit()` di tengah request.
    """
    org_id = get_user_org_id(user)
    org_val = str(org_id) if org_id is not None else ""
    is_super_val = "true" if is_super_admin(user) else "false"
    db.info["rls_context"] = (org_val, is_super_val)

    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    db.execute(
        text(
            "SELECT "
            "set_config('app.current_org', :org_id, true), "
            "set_config('app.is_super_admin', :is_super, true), "
            "set_config('app.rls_enforced', 'true', true)"
        ),
        {"org_id": org_val, "is_super": is_super_val},
    )


def ensure_active_organization(db: Session, user: User) -> Organization | None:
    """Pastikan organisasi user aktif (kecuali Super Admin dan DEMO_VIEWER)."""
    if is_super_admin(user) or user.role == Role.DEMO_VIEWER:
        if user.organization_id is None:
            return None
        return db.query(Organization).filter(Organization.id == user.organization_id).first()

    org_id = get_user_org_id(user)
    if org_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun belum terhubung ke organisasi yang valid",
        )

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org is None or not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisasi Anda sedang tidak aktif. Hubungi pengelola platform.",
        )
    return org


def require_super_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if not is_super_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses dibatasi hanya untuk Super Admin platform",
        )
    return current_user


def require_verified_email(
    current_user: User = Depends(get_current_user),
) -> User:
    """Pastikan pengguna dengan alamat email sudah memverifikasi emailnya.

    Akun siswa buatan guru/admin tanpa email tetap diizinkan.
    """
    if is_super_admin(current_user) or current_user.role == Role.DEMO_VIEWER:
        return current_user
    if (
        getattr(current_user, "email", None)
        and getattr(current_user, "email_verified_at", None) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "EMAIL_NOT_VERIFIED",
                "message": "Email Anda belum diverifikasi. Silakan cek kotak masuk atau kirim ulang tautan verifikasi.",
            },
        )
    return current_user


def require_org_role(*allowed_roles: str):
    """Cek peran organisasi (`ORG_ADMIN`, `GURU`, `SISWA`, atau role utama)."""

    def checker(current_user: User = Depends(get_current_user)) -> User:
        if is_super_admin(current_user):
            return current_user
        effective_role = getattr(current_user, "org_role", None) or current_user.role
        if current_user.role in allowed_roles or effective_role in allowed_roles:
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tidak memiliki hak akses pada organisasi ini",
        )

    return checker


def apply_org_filter(query, model, user: User, allow_public: bool = False):
    """Batasi query ke organisasi pengguna; Super Admin melihat semua organisasi."""
    if is_super_admin(user):
        return query

    org_id = get_user_org_id(user)
    if org_id is None:
        return query.filter(false())

    if allow_public and hasattr(model, "visibility"):
        return query.filter(
            or_(model.organization_id == org_id, model.visibility == "PUBLIC")
        )
    return query.filter(model.organization_id == org_id)


def apply_student_content_filter(
    query, model, user: User, org: Organization | None = None
):
    """Filter konten yang boleh diakses siswa/pengguna umum.

    - Super Admin: semua konten.
    - Pengguna umum di org `PLATFORM`: hanya konten `PUBLIC`.
    - Siswa sekolah/organisasi: konten organisasinya sendiri (ditambah `PUBLIC`
      bila organisasi mengaktifkan `allow_public_content`).
    """
    if is_super_admin(user):
        return query

    org_id = get_user_org_id(user)
    if org_id is None:
        return query.filter(false())

    if org is not None and org.org_type == "PLATFORM" and hasattr(model, "visibility"):
        return query.filter(model.visibility == "PUBLIC")

    if (
        org is not None
        and getattr(org, "allow_public_content", False)
        and hasattr(model, "visibility")
    ):
        return query.filter(
            or_(model.organization_id == org_id, model.visibility == "PUBLIC")
        )

    return query.filter(model.organization_id == org_id)


def can_manage_content(user: User, item) -> bool:
    """Cek izin ubah/hapus konten (soal, tryout, latihan)."""
    if is_super_admin(user):
        return True
    if user.role not in (Role.ADMIN, Role.GURU):
        return False

    user_org_id = get_user_org_id(user)
    item_org_id = getattr(item, "organization_id", None)
    if user_org_id is None or item_org_id != user_org_id:
        return False

    # Konten PUBLIC hanya boleh dimodifikasi Super Admin
    if getattr(item, "visibility", "ORG") == "PUBLIC":
        return False

    return True


def ensure_same_org_or_super_admin(
    user: User,
    item,
    detail: str = "Akses ditolak: data berada di luar organisasi Anda",
) -> None:
    if is_super_admin(user):
        return
    user_org_id = get_user_org_id(user)
    item_org_id = getattr(item, "organization_id", None)
    if user_org_id is None or item_org_id != user_org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )


def resolve_write_org_id(user: User, requested_org_id: int | None = None) -> int:
    """Tentukan `organization_id` saat membuat entitas baru."""
    if is_super_admin(user) and requested_org_id is not None:
        return requested_org_id

    org_id = get_user_org_id(user)
    if org_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisasi pengguna belum ditetapkan",
        )
    return org_id
