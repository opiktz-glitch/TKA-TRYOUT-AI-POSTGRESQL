import auth
import jwt
from config import ALGORITHM, DEMO_SECRET_KEY
from database import get_db
from demo_access import demo_safe_user_query, request_has_demo_token
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from models import User
from roles import Role
from sqlalchemy.orm import Session

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login"
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,

        detail="Token tidak valid",

        headers={
            "WWW-Authenticate": "Bearer"
        }
    )

    is_demo_token = request_has_demo_token(token)

    try:
        payload = jwt.decode(
            token,
            DEMO_SECRET_KEY if is_demo_token else auth.get_active_secret_key(db),
            algorithms=[ALGORITHM]
        )


        username = payload.get("sub")
        sid = payload.get("sid")
        demo_token = payload.get("demo") is True
        token_role = payload.get("role")
        token_version = payload.get("tv")


        if username is None:

            raise credentials_exception


    except (jwt.PyJWTError, RuntimeError):

        # RuntimeError di sini berarti get_active_secret_key() tidak
        # menemukan SECRET_KEY sama sekali (harusnya tidak pernah
        # terjadi setelah bootstrap saat startup) — tetap dibalas
        # sebagai 401 biasa, bukan 500, supaya tidak membocorkan
        # detail internal ke client.
        # jwt.PyJWTError adalah kelas dasar SEMUA error decode PyJWT
        # (token expired, signature salah, format rusak, dll) — sama
        # seperti JWTError di python-jose dulu, jadi perilakunya tidak
        # berubah: semua kegagalan tetap dibalas 401 di sini.
        raise credentials_exception


    user = (
        demo_safe_user_query(
            db,
            include_session_fields=not is_demo_token,
        )
        .filter(
            User.username == username
        )
        .first()
    )


    if user is None:

        raise credentials_exception

    if user.role != token_role:
        raise credentials_exception

    if (
        not demo_token
        and token_version is not None
        and int(token_version) != int(getattr(user, "token_version", 1) or 1)
    ):
        raise credentials_exception


    if not user.is_active:

        raise HTTPException(
            status_code=400,
            detail="User tidak aktif"
        )


    # -----------------------------------------------------
    # SINGLE-SESSION ENFORCEMENT
    #
    # Token bisa saja masih valid secara kriptografis (belum
    # "exp") tapi sesinya sudah dicabut di database — lewat
    # Logout manual, atau 'Paksa Logout' oleh ADMIN, atau
    # ter-overwrite karena hal lain. Tanpa cek ini, token lama
    # tetap bisa dipakai sampai kedaluwarsa alami walau sudah
    # di-logout secara eksplisit.
    # -----------------------------------------------------

    if demo_token:
        if user.role != Role.DEMO_VIEWER or sid is not None:
            raise credentials_exception
    elif sid is None or user.active_session_id != sid:

        raise HTTPException(
            status_code=401,
            detail=(
                "Sesi Anda sudah berakhir (mungkin sudah logout, "
                "atau login dari perangkat lain). Silakan login "
                "kembali."
            ),
            headers={"WWW-Authenticate": "Bearer"}
        )

    from tenant_scope import apply_rls_context, ensure_active_organization

    ensure_active_organization(db, user)
    apply_rls_context(db, user)

    return user

# ==========================================
# ROLE CHECKER
# ==========================================

def require_role(*allowed_roles):

    def role_checker(
        current_user: User = Depends(
            get_current_user
        )
    ):

        if current_user.role not in allowed_roles:

            raise HTTPException(
                status_code=403,
                detail="Tidak memiliki hak akses"
            )


        return current_user


    return role_checker