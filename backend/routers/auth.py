from datetime import datetime, timedelta
import re
import secrets

import config
from audit_log import record_audit_log
from auth import (
    bump_token_version,
    create_access_token,
    create_demo_access_token,
    end_session,
    generate_raw_token,
    hash_password,
    hash_token,
    is_session_active,
    issue_refresh_token,
    revoke_all_refresh_tokens,
    start_session,
    verify_password,
)
from config import ACCESS_TOKEN_EXPIRE_MINUTES
from database import get_db, get_primary_db, utc_now
from config import DEMO_DATABASE_URL, DEMO_SECRET_KEY
from dependencies import get_current_user
from email_service import send_email
from fastapi import APIRouter, Depends, HTTPException, Request
from models import (
    EmailVerificationToken,
    JoinRequest,
    Organization,
    RefreshToken,
    Student,
    User,
)
from pydantic import BaseModel, Field
from roles import Role
from schemas import (
    ChangePassword,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MyProfileUpdate,
    RefreshTokenRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
)
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from turnstile import verify_turnstile_token

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


# ==========================================
# RATE LIMITING LOGIN (sederhana, in-memory)
#
# Catatan: penyimpanan di memori proses, jadi
# akan reset kalau server di-restart dan tidak
# terbagi antar banyak instance server. Untuk
# skala produksi yang lebih besar, pertimbangkan
# slowapi + Redis.
# ==========================================

MAX_FAILED_ATTEMPTS = 5
MAX_IP_FAILED_ATTEMPTS = 25
LOCKOUT_MINUTES = 15

_failed_attempts: dict[str, list[datetime]] = {}


from client_ip import get_client_ip


def _get_client_ip(request: Request) -> str:
    return get_client_ip(request)


def _get_recent_failures(key: str) -> list[datetime]:
    cutoff = utc_now() - timedelta(minutes=LOCKOUT_MINUTES)
    attempts = _failed_attempts.get(key, [])
    attempts = [t for t in attempts if t > cutoff]

    if attempts:
        _failed_attempts[key] = attempts
    else:
        # PENTING: hapus key-nya sepenuhnya (bukan cuma diisi list
        # kosong) begitu semua attempt-nya kedaluwarsa. Tanpa ini,
        # dict _failed_attempts akan MEMBESAR TANPA BATAS kalau ada
        # yang mencoba login dengan banyak username acak/berbeda-beda
        # (username enumeration) — tiap username unik yang pernah
        # dicoba akan meninggalkan entri kosong permanen di memori
        # sampai server di-restart. Dengan dihapus di sini, memori
        # otomatis bersih sendiri untuk username yang sudah tidak
        # aktif gagal login lagi.
        _failed_attempts.pop(key, None)

    return attempts



def _register_failure(key: str):
    _failed_attempts.setdefault(key, []).append(utc_now())


def _reset_failures(key: str):
    _failed_attempts.pop(key, None)


# ==========================================
# LOGIN
# ==========================================

@router.post(
    "/login",
    response_model=LoginResponse
)
def login(
    login_data: LoginRequest,
    request: Request,
    db: Session = Depends(get_primary_db)
):

    user_key = f"user:{login_data.username.lower()}"
    client_ip = _get_client_ip(request)
    ip_key = f"ip:{client_ip}" if client_ip != "unknown" else None

    recent_user_failures = _get_recent_failures(user_key)
    recent_ip_failures = _get_recent_failures(ip_key) if ip_key else []

    if (
        len(recent_user_failures) >= MAX_FAILED_ATTEMPTS
        or len(recent_ip_failures) >= MAX_IP_FAILED_ATTEMPTS
    ):
        raise HTTPException(
            status_code=429,
            detail=(
                f"Terlalu banyak percobaan login gagal. "
                f"Coba lagi dalam {LOCKOUT_MINUTES} menit."
            )
        )

    identifier = login_data.username.strip()
    user = (
        db.query(User)
        .filter(
            or_(
                User.username == identifier,
                func.lower(User.email) == identifier.lower(),
            )
        )
        .first()
    )


    if not user:

        _register_failure(user_key)
        if ip_key:
            _register_failure(ip_key)

        return LoginResponse(
            success=False,
            message="salah"
        )


    if not user.is_active:

        return LoginResponse(
            success=False,
            message="User tidak aktif"
        )


    if not verify_password(
        login_data.password,
        user.password_hash
    ):

        _register_failure(user_key)
        if ip_key:
            _register_failure(ip_key)

        return LoginResponse(
            success=False,
            message="salah"
        )

    if user.role == Role.DEMO_VIEWER and (
        not DEMO_DATABASE_URL or not DEMO_SECRET_KEY
    ):
        raise HTTPException(
            status_code=503,
            detail="Akses demo belum dikonfigurasi sepenuhnya.",
        )

    # -----------------------------------------------------
    # SINGLE-SESSION ENFORCEMENT
    #
    # Kredensial benar, TAPI kalau akun ini masih punya sesi
    # aktif di tempat lain (belum logout & belum kedaluwarsa
    # dengan sendirinya), tolak login baru ini. Ini yang
    # mencegah 1 akun dipakai bersamaan di 2 device saat
    # tryout (lihat auth.py: is_session_active()).
    #
    # PENGECUALIAN: berlaku HANYA untuk SISWA. ADMIN & GURU
    # tidak pernah ditolak — untuk mereka, login baru langsung
    # "mengambil alih" dan sesi lama otomatis ter-logout begitu
    # start_session() di bawah menimpa active_session_id-nya,
    # tanpa perlu tombol 'Paksa Logout'. Pembatasan single-
    # session ini memang niatnya mencegah joki/berbagi akun SAAT
    # TRYOUT, yang cuma relevan untuk SISWA.
    #
    # Sengaja TIDAK dihitung sebagai "percobaan gagal" di rate
    # limiter di atas — kredensialnya benar, cuma ditolak
    # karena kebijakan sesi.
    # -----------------------------------------------------

    if user.role == Role.SISWA and is_session_active(user):
        return LoginResponse(
            success=False,
            message=(
                "Akun ini sedang digunakan di perangkat/browser "
                "lain. Logout dari sana dulu, atau hubungi ADMIN "
                "untuk memaksa logout sesi tersebut."
            )
        )


    _reset_failures(user_key)

    expires = timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    if user.role == Role.DEMO_VIEWER:
        session_id = None
        refresh_tok = None
    else:
        session_id = start_session(user, expires)
        refresh_tok = issue_refresh_token(db, user, request.headers.get("user-agent"))
        db.commit()


    token_data = {
        "sub": user.username,
        "role": user.role,
        "org_id": user.organization_id,
        "tv": int(getattr(user, "token_version", 1) or 1),
    }
    if session_id:
        token_data["sid"] = session_id
    else:
        token_data["demo"] = True

    if user.role == Role.DEMO_VIEWER:
        token = create_demo_access_token(token_data, expires)
    else:
        token = create_access_token(
            data=token_data,
            db=db,
            expires_delta=expires
        )


    email_verified = bool(
        not getattr(user, "email", None)
        or getattr(user, "email_verified_at", None) is not None
    )

    return LoginResponse(
        success=True,
        message="Login berhasil",
        access_token=token,
        token_type="bearer",
        refresh_token=refresh_tok,
        email_verified=email_verified,
    )


# ==========================================
# LOGOUT
# ==========================================

@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Membebaskan slot sesi user ini, supaya akun yang sama
    bisa langsung login lagi di tempat lain tanpa perlu
    menunggu token-nya kedaluwarsa secara alami."""

    if current_user.role != Role.DEMO_VIEWER:
        end_session(current_user)
        db.commit()

    return {"message": "Logout berhasil"}


# ==========================================
# CURRENT USER
# ==========================================

@router.get(
    "/me",
    response_model=UserResponse
)
def me(
    current_user: User = Depends(
        get_current_user
    )
):

    return current_user


# =========================================================
# UPDATE PROFIL AKUN SENDIRI (NAMA TAMPILAN)
#
# Berlaku untuk semua role (ADMIN, GURU, SISWA) — hanya
# mengubah t_user.full_name milik akun yang sedang login.
# =========================================================

@router.put("/profile", response_model=UserResponse)
def update_my_account_profile(
    profile_data: MyProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role == Role.DEMO_VIEWER:
        raise HTTPException(
            status_code=403,
            detail="Mode demo tidak dapat mengubah profil akun.",
        )

    current_user.full_name = profile_data.full_name.strip()

    if profile_data.email is not None:
        clean_email = profile_data.email.strip().lower()
        if clean_email:
            if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
                raise HTTPException(
                    status_code=400,
                    detail="Format alamat email tidak valid.",
                )
            dup = (
                db.query(User.id)
                .filter(
                    func.lower(User.email) == clean_email,
                    User.id != current_user.id,
                )
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=400,
                    detail="Email sudah digunakan oleh akun lain.",
                )
            if (current_user.email or "").lower() != clean_email:
                current_user.email = clean_email
                if getattr(current_user, "is_super_admin", False):
                    current_user.email_verified_at = utc_now()
                else:
                    current_user.email_verified_at = None
        else:
            current_user.email = None
            current_user.email_verified_at = None

    db.commit()
    db.refresh(current_user)

    return current_user


# =========================================================
# CHANGE PASSWORD USER SENDIRI
# =========================================================

@router.put("/change-password")
def change_password(
    password_data: ChangePassword,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # -----------------------------------------------------
    # Validasi password baru
    # -----------------------------------------------------

    if len(password_data.new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password baru minimal 6 karakter"
        )

    # -----------------------------------------------------
    # Verifikasi password lama
    # -----------------------------------------------------

    if not verify_password(
        password_data.current_password,
        current_user.password_hash
    ):
        raise HTTPException(
            status_code=400,
            detail="Password lama tidak benar"
        )

    # -----------------------------------------------------
    # Pastikan password baru berbeda
    # -----------------------------------------------------

    if verify_password(
        password_data.new_password,
        current_user.password_hash
    ):
        raise HTTPException(
            status_code=400,
            detail="Password baru harus berbeda dengan password lama"
        )

    # -----------------------------------------------------
    # Hash password baru
    # -----------------------------------------------------

    current_user.password_hash = hash_password(
        password_data.new_password
    )
    current_user.must_change_password = False
    revoke_all_refresh_tokens(db, current_user.id)

    db.commit()

    return {
        "success": True,
        "message": "Password berhasil diubah"
    }


# =========================================================
# HELPER EMAIL & REGISTRASI PUBLIK (TAHAP 3)
# =========================================================

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RESEND_WINDOW_MINUTES = 1
_RESEND_DAILY_MAX = 5
_public_rate_buckets: dict[str, list[datetime]] = {}


def _enforce_public_rate_limit(key: str, max_hits: int, window_minutes: int) -> None:
    cutoff = utc_now() - timedelta(minutes=window_minutes)
    hits = [t for t in _public_rate_buckets.get(key, []) if t > cutoff]
    if len(hits) >= max_hits:
        _public_rate_buckets[key] = hits
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak permintaan. Silakan tunggu sebentar sebelum mencoba lagi.",
        )
    hits.append(utc_now())
    _public_rate_buckets[key] = hits


def _build_unique_username(db: Session, email: str) -> str:
    local = re.sub(r"[^a-z0-9._-]", "", email.split("@", 1)[0].lower()) or "user"
    base = local[:24]
    candidate = base
    for _ in range(8):
        if not db.query(User.id).filter(User.username == candidate).first():
            return candidate
        candidate = f"{base[:18]}_{secrets.token_hex(3)}"
    return f"u_{secrets.token_hex(6)}"


def _issue_email_token(
    db: Session,
    user: User,
    purpose: str,
    ttl: timedelta,
) -> str:
    now = utc_now()
    (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.purpose == purpose,
            EmailVerificationToken.used_at.is_(None),
        )
        .update({"used_at": now}, synchronize_session=False)
    )
    raw = generate_raw_token()
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=purpose,
            expires_at=now + ttl,
        )
    )
    return raw


@router.post("/register")
async def register_public(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_primary_db),
):
    client_ip = _get_client_ip(request)
    _enforce_public_rate_limit(f"reg:{client_ip}", max_hits=10, window_minutes=15)

    if not payload.agree_terms:
        raise HTTPException(
            status_code=400,
            detail="Anda wajib menyetujui Syarat & Ketentuan serta Kebijakan Privasi.",
        )

    await verify_turnstile_token(payload.turnstile_token, client_ip)

    email = payload.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Format email tidak valid.")

    full_name = payload.full_name.strip()
    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Nama lengkap minimal 2 karakter.")

    existing = db.query(User.id).filter(func.lower(User.email) == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email sudah terdaftar.")

    platform_org = (
        db.query(Organization).filter(Organization.slug == "platform").first()
    )
    if not platform_org:
        raise HTTPException(
            status_code=503,
            detail="Organisasi platform belum tersedia. Jalankan pembaruan skema database.",
        )

    target_org = platform_org
    join_request_org: Organization | None = None
    join_code = (payload.join_code or "").strip()
    if join_code:
        found_org = (
            db.query(Organization)
            .filter(
                func.upper(Organization.join_code) == join_code.upper(),
                Organization.is_active.is_(True),
            )
            .first()
        )
        if not found_org or getattr(found_org, "join_policy", "APPROVAL") == "CLOSED":
            raise HTTPException(
                status_code=400,
                detail="Kode gabung tidak valid atau organisasi tidak menerima anggota baru.",
            )
        if getattr(found_org, "join_policy", "APPROVAL") == "AUTO":
            target_org = found_org
        else:
            join_request_org = found_org

    user = User(
        username=_build_unique_username(db, email),
        password_hash=hash_password(payload.password),
        full_name=full_name,
        email=email,
        role=Role.SISWA,
        is_active=True,
        organization_id=target_org.id,
        auth_provider="LOCAL",
        email_verified_at=None,
    )
    db.add(user)
    db.flush()

    student = Student(
        user_id=user.id,
        student_code=f"PUB-{user.id:06d}",
        full_name=full_name,
        school_name=target_org.name if target_org.id != platform_org.id else "Umum",
    )
    db.add(student)

    join_status = None
    if join_request_org is not None:
        db.add(
            JoinRequest(
                user_id=user.id,
                organization_id=join_request_org.id,
                requested_role=Role.SISWA,
                status="PENDING",
                note="Pengajuan saat pendaftaran mandiri",
            )
        )
        join_status = "PENDING"
    elif target_org.id != platform_org.id:
        join_status = "JOINED"

    raw_token = _issue_email_token(db, user, "VERIFY_EMAIL", timedelta(hours=24))
    verify_url = f"{config.APP_BASE_URL}/verifikasi-email?token={raw_token}"
    send_email(
        db,
        email,
        "VERIFY_EMAIL",
        {"full_name": full_name, "action_url": verify_url},
    )
    record_audit_log(
        db,
        user,
        "REGISTER_PUBLIC",
        target_type="user",
        target_id=user.id,
        detail=f"Registrasi mandiri ({email})",
    )
    db.commit()

    return {
        "success": True,
        "message": "Pendaftaran berhasil. Silakan cek email Anda untuk verifikasi akun.",
        "email_verified": False,
        "join_status": join_status,
    }


@router.post("/verify-email")
def verify_email(
    payload: VerifyEmailRequest,
    db: Session = Depends(get_primary_db),
):
    token_row = (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.token_hash == hash_token(payload.token.strip()),
            EmailVerificationToken.purpose == "VERIFY_EMAIL",
        )
        .first()
    )
    now = utc_now()
    if (
        not token_row
        or token_row.used_at is not None
        or token_row.expires_at < now
    ):
        raise HTTPException(
            status_code=400,
            detail="Tautan verifikasi tidak valid atau sudah kedaluwarsa.",
        )

    user = db.query(User).filter(User.id == token_row.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")

    user.email_verified_at = now
    token_row.used_at = now
    db.commit()
    return {"success": True, "message": "Email berhasil diverifikasi."}


@router.post("/resend-verification")
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_primary_db),
):
    client_ip = _get_client_ip(request)
    email = (payload.email or "").strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Alamat email wajib diisi.")

    _enforce_public_rate_limit(
        f"resend:min:{email}", max_hits=1, window_minutes=_RESEND_WINDOW_MINUTES
    )
    _enforce_public_rate_limit(
        f"resend:day:{email}", max_hits=_RESEND_DAILY_MAX, window_minutes=24 * 60
    )
    _enforce_public_rate_limit(f"resend:ip:{client_ip}", max_hits=15, window_minutes=60)

    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user and user.is_active and user.email_verified_at is None:
        raw_token = _issue_email_token(db, user, "VERIFY_EMAIL", timedelta(hours=24))
        verify_url = f"{config.APP_BASE_URL}/verifikasi-email?token={raw_token}"
        send_email(
            db,
            email,
            "VERIFY_EMAIL",
            {"full_name": user.full_name or user.username, "action_url": verify_url},
        )
        db.commit()

    return {
        "success": True,
        "message": "Jika email terdaftar dan belum terverifikasi, tautan baru telah dikirim.",
    }


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_primary_db),
):
    client_ip = _get_client_ip(request)
    await verify_turnstile_token(payload.turnstile_token, client_ip)

    email = payload.email.strip().lower()
    _enforce_public_rate_limit(f"fp:ip:{client_ip}", max_hits=10, window_minutes=15)
    _enforce_public_rate_limit(f"fp:email:{email}", max_hits=5, window_minutes=60)

    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user and user.is_active:
        raw_token = _issue_email_token(
            db, user, "RESET_PASSWORD", timedelta(minutes=45)
        )
        reset_url = f"{config.APP_BASE_URL}/reset-password?token={raw_token}"
        send_email(
            db,
            email,
            "RESET_PASSWORD",
            {"full_name": user.full_name or user.username, "action_url": reset_url},
        )
        db.commit()

    return {
        "success": True,
        "message": "Jika email terdaftar, tautan reset kata sandi telah dikirim.",
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_primary_db),
):
    token_row = (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.token_hash == hash_token(payload.token.strip()),
            EmailVerificationToken.purpose == "RESET_PASSWORD",
        )
        .first()
    )
    now = utc_now()
    if (
        not token_row
        or token_row.used_at is not None
        or token_row.expires_at < now
    ):
        raise HTTPException(
            status_code=400,
            detail="Tautan reset kata sandi tidak valid atau sudah kedaluwarsa.",
        )

    user = db.query(User).filter(User.id == token_row.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Akun tidak aktif atau tidak ditemukan.")

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    token_row.used_at = now
    end_session(user)
    bump_token_version(user)
    revoke_all_refresh_tokens(db, user.id)
    db.commit()

    return {
        "success": True,
        "message": "Kata sandi berhasil diperbarui. Silakan login kembali.",
    }


@router.post("/refresh", response_model=LoginResponse)
def refresh_access_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_primary_db),
):
    now = utc_now()
    token_row = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == hash_token(payload.refresh_token.strip()))
        .first()
    )
    if (
        not token_row
        or token_row.revoked_at is not None
        or token_row.expires_at < now
    ):
        raise HTTPException(status_code=401, detail="Refresh token tidak valid atau kedaluwarsa.")

    user = db.query(User).filter(User.id == token_row.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Akun tidak aktif.")

    if not user.active_session_id or not is_session_active(user):
        raise HTTPException(status_code=401, detail="Sesi telah berakhir. Silakan login kembali.")

    token_row.revoked_at = now
    new_refresh = issue_refresh_token(db, user, request.headers.get("user-agent"))
    expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    user.active_session_expires_at = now + expires
    db.commit()

    token_data = {
        "sub": user.username,
        "role": user.role,
        "org_id": user.organization_id,
        "tv": int(getattr(user, "token_version", 1) or 1),
        "sid": user.active_session_id,
    }
    access_token = create_access_token(data=token_data, db=db, expires_delta=expires)
    return LoginResponse(
        success=True,
        message="Token diperbarui",
        access_token=access_token,
        token_type="bearer",
        refresh_token=new_refresh,
        email_verified=bool(
            not getattr(user, "email", None)
            or getattr(user, "email_verified_at", None) is not None
        ),
    )


@router.post("/logout-all")
def logout_all_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != Role.DEMO_VIEWER:
        end_session(current_user)
        bump_token_version(current_user)
        revoke_all_refresh_tokens(db, current_user.id)
        db.commit()
    return {"success": True, "message": "Semua sesi perangkat telah dicabut."}


class PrivacyUpdateRequest(BaseModel):
    leaderboard_opt_out: bool


class DeleteMyAccountRequest(BaseModel):
    password: str = Field(..., min_length=1)


@router.patch("/privacy")
def update_my_privacy(
    payload: PrivacyUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == Role.DEMO_VIEWER:
        raise HTTPException(status_code=403, detail="Mode demo tidak dapat mengubah pengaturan privasi.")
    current_user.leaderboard_opt_out = bool(payload.leaderboard_opt_out)
    db.commit()
    return {
        "success": True,
        "leaderboard_opt_out": current_user.leaderboard_opt_out,
    }


@router.post("/delete-my-account")
def delete_my_account(
    payload: DeleteMyAccountRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == Role.DEMO_VIEWER or getattr(current_user, "is_super_admin", False):
        raise HTTPException(status_code=403, detail="Akun ini tidak dapat dihapus mandiri.")

    client_ip = _get_client_ip(request)
    _enforce_public_rate_limit(f"delacc:u:{current_user.id}", max_hits=5, window_minutes=15)
    _enforce_public_rate_limit(f"delacc:ip:{client_ip}", max_hits=10, window_minutes=15)

    if not verify_password(payload.password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Kata sandi tidak sesuai.")

    if current_user.role == Role.ADMIN and current_user.organization_id:
        admin_count = (
            db.query(func.count(User.id))
            .filter(
                User.organization_id == current_user.organization_id,
                User.role == Role.ADMIN,
                User.is_active.is_(True),
            )
            .scalar()
            or 0
        )
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="Admin terakhir organisasi tidak dapat menghapus akun sebelum menunjuk admin pengganti.",
            )

    current_user.is_active = False
    current_user.full_name = "Akun Dihapus"
    current_user.email = None
    current_user.username = f"deleted_{current_user.id}_{secrets.token_hex(4)}"
    end_session(current_user)
    bump_token_version(current_user)
    revoke_all_refresh_tokens(db, current_user.id)

    record_audit_log(
        db,
        current_user,
        "DELETE_MY_ACCOUNT",
        target_type="user",
        target_id=current_user.id,
        detail="Pengguna menghapus/menonaktifkan akun secara mandiri",
    )
    db.commit()
    return {"success": True, "message": "Akun Anda telah dinonaktifkan dan dianonimkan."}