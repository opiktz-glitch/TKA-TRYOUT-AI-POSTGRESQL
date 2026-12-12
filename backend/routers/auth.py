from datetime import datetime, timedelta

from auth import (
    create_access_token,
    create_demo_access_token,
    end_session,
    hash_password,
    is_session_active,
    start_session,
    verify_password,
)
from config import ACCESS_TOKEN_EXPIRE_MINUTES
from database import get_db, get_primary_db, utc_now
from config import DEMO_DATABASE_URL, DEMO_SECRET_KEY
from dependencies import get_current_user
from fastapi import APIRouter, Depends, HTTPException, Request
from models import User
from roles import Role
from schemas import (
    ChangePassword,
    LoginRequest,
    LoginResponse,
    MyProfileUpdate,
    UserResponse,
)
from sqlalchemy.orm import Session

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


def _get_client_ip(request: Request) -> str:
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    forwarded_for = request.headers.get("x-forwarded-for", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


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

    user = (
        db.query(User)
        .filter(
            User.username
            == login_data.username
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
    else:
        session_id = start_session(user, expires)
        db.commit()


    token_data = {
        "sub": user.username,
        "role": user.role,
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


    return LoginResponse(
        success=True,
        message="Login berhasil",
        access_token=token,
        token_type="bearer"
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
    current_user.full_name = profile_data.full_name.strip()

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

    db.commit()

    return {
        "success": True,
        "message": "Password berhasil diubah"
    }