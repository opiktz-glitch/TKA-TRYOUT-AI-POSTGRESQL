import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import config
import jwt
from config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, DEMO_SECRET_KEY, REFRESH_TOKEN_EXPIRE_DAYS
from database import utc_now
from fastapi import HTTPException
from models import AppSetting, RefreshToken
from sqlalchemy.orm import Session

# ==========================================
# SECRET_KEY DINAMIS (disimpan di database)
#
# SECRET_KEY dipakai untuk menandatangani JWT (login) DAN
# menurunkan kunci enkripsi setting sensitif lain (lihat
# ai_providers.py). Supaya admin bisa menggantinya kapan saja
# dari halaman Pengaturan tanpa edit file .env / restart server,
# nilai yang benar-benar dipakai runtime disimpan di tabel
# t_app_setting, bukan dibaca sekali saat proses start seperti
# konstanta biasa.
#
# KONSEKUENSI PENTING (disengaja, bukan bug):
# Mengganti/merotasi SECRET_KEY membuat SEMUA token JWT yang
# sudah terbit (siapa pun yang sedang login, termasuk admin yang
# melakukan penggantian) langsung tidak valid lagi. Ini perilaku
# yang benar untuk operasi keamanan seperti ini — bukan diam-diam
# dibiarkan lolos.
# ==========================================

SECRET_KEY_SETTING_KEY = "auth:secret_key"
SECRET_KEY_CHANGED_BY_SETTING_KEY = "auth:secret_key:changed_by"

MIN_SECRET_KEY_LENGTH = 32


def generate_secret_key() -> str:
    """Key acak yang aman secara kriptografis untuk tombol 'Rotasi'."""
    return secrets.token_urlsafe(64)


def get_active_secret_key(db: Session) -> str:
    """
    Mengambil SECRET_KEY yang SEDANG aktif dipakai aplikasi.

    Urutan prioritas:
    1. Nilai tersimpan di t_app_setting (sumber kebenaran utama
       setelah bootstrap_secret_key() pernah berjalan).
    2. Fallback ke config.SECRET_KEY (.env) — seharusnya cuma
       kepakai sesaat sebelum bootstrap sempat jalan.
    """

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == SECRET_KEY_SETTING_KEY)
        .first()
    )

    if setting and setting.value.strip():
        return setting.value.strip()

    if config.SECRET_KEY:
        return config.SECRET_KEY

    raise RuntimeError(
        "SECRET_KEY belum tersedia sama sekali (bootstrap belum "
        "berjalan). Ini seharusnya tidak terjadi — restart server."
    )


def bootstrap_secret_key(db: Session) -> None:
    """
    Dipanggil SEKALI saat aplikasi start (lihat main.py) untuk
    memastikan selalu ada SECRET_KEY tersimpan di database, supaya
    instalasi baru tidak wajib mengisi .env sama sekali.

    - Sudah ada di database -> tidak melakukan apa-apa (nilai di
      .env, kalau ada, diabaikan sepenuhnya).
    - Belum ada tapi .env berisi SECRET_KEY -> dipindahkan
      (migrasi) apa adanya ke database, supaya upgrade dari versi
      lama tidak mendadak membuat semua akun ter-logout.
    - Keduanya kosong (instalasi baru) -> generate key acak baru.
    """

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == SECRET_KEY_SETTING_KEY)
        .first()
    )

    if setting and setting.value.strip():
        return

    value = config.SECRET_KEY or generate_secret_key()

    if setting:
        setting.value = value
    else:
        db.add(AppSetting(key=SECRET_KEY_SETTING_KEY, value=value))

    db.commit()


def set_secret_key(
    db: Session,
    new_value: str,
    changed_by: str | None = None,
) -> None:
    """
    Mengganti SECRET_KEY aktif (dipakai endpoint 'Simpan' & 'Rotasi'
    di Pengaturan > Keamanan). Menyimpan juga siapa & kapan terakhir
    diganti untuk ditampilkan di UI (kapan diambil dari
    AppSetting.updated_at, otomatis ter-update lewat onupdate).

    Tidak melakukan commit — caller (endpoint) yang bertanggung
    jawab commit, supaya bisa digabung dalam satu transaksi kalau
    perlu.
    """

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == SECRET_KEY_SETTING_KEY)
        .first()
    )

    if setting:
        setting.value = new_value
    else:
        db.add(AppSetting(key=SECRET_KEY_SETTING_KEY, value=new_value))

    changed_by_setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == SECRET_KEY_CHANGED_BY_SETTING_KEY)
        .first()
    )

    label = changed_by or "-"

    if changed_by_setting:
        changed_by_setting.value = label
    else:
        db.add(
            AppSetting(
                key=SECRET_KEY_CHANGED_BY_SETTING_KEY,
                value=label,
            )
        )


# ==========================================
# PASSWORD
#
# Pakai library "bcrypt" langsung, TANPA passlib.
#
# Alasan: passlib (rilis terakhir 1.7.4, tahun 2020, sudah
# tidak di-maintain) melakukan deteksi versi backend lewat
# atribut bcrypt.__about__ yang sudah dihapus di bcrypt>=5.0.
# Ini bikin proses login CRASH (500 error) dengan pesan
# error yang menyesatkan ("password cannot be longer than
# 72 bytes") padahal akar masalahnya bukan soal panjang
# password sama sekali. Memanggil bcrypt langsung
# menghilangkan lapisan passlib itu sepenuhnya, sehingga
# bebas dari kelas bug ini untuk versi bcrypt berapa pun ke
# depannya.
#
# Hash yang sudah tersimpan di database TETAP KOMPATIBEL —
# passlib dulu juga memakai bcrypt di baliknya dan
# menghasilkan hash berformat bcrypt standar ($2b$...), jadi
# tidak perlu migrasi data / reset password user manapun.
# ==========================================

# Batas keras bcrypt: hanya 72 byte pertama dari password
# yang benar-benar dipakai untuk hashing. Divalidasi secara
# eksplisit di sini (bukan dibiarkan terpotong diam-diam)
# supaya user dapat pesan error yang jelas, bukan perilaku
# yang membingungkan seperti kasus ProtonMail yang pernah
# jadi kontroversi karena diam-diam memotong password.
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:

    password_bytes = password.encode("utf-8")

    if len(password_bytes) > MAX_PASSWORD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=(
                "Password terlalu panjang "
                f"(maksimal {MAX_PASSWORD_BYTES} karakter)"
            )
        )

    hashed = bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt()
    )

    return hashed.decode("utf-8")


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    password_bytes = plain_password.encode("utf-8")

    # Password lebih dari 72 byte otomatis dianggap tidak
    # cocok (bukan error) — supaya alur login tetap membalas
    # "salah" seperti biasa, bukan crash.
    if len(password_bytes) > MAX_PASSWORD_BYTES:
        return False

    return bcrypt.checkpw(
        password_bytes,
        hashed_password.encode("utf-8")
    )


# ==========================================
# SESI LOGIN AKTIF (single-session enforcement)
#
# Lihat catatan panjang di models.py (User.active_session_id)
# untuk alasan desainnya. Ringkasnya: 1 akun cuma boleh dipakai
# login di satu tempat pada satu waktu.
# ==========================================

def generate_session_id() -> str:
    return secrets.token_urlsafe(24)


def is_session_active(user) -> bool:
    """True kalau user SEDANG punya sesi login yang masih
    berlaku (belum logout & belum kedaluwarsa dengan sendirinya).

    PENTING: pakai datetime.utcnow() (naive) di sini, BUKAN
    datetime.now(timezone.utc) — kolom active_session_expires_at
    tersimpan tanpa timezone (konsisten dengan created_at di
    seluruh models.py), jadi membandingkannya dengan datetime
    timezone-aware akan melempar TypeError."""

    if not user.active_session_id:
        return False

    if not user.active_session_expires_at:
        return False

    return user.active_session_expires_at > utc_now()


def start_session(user, expires_delta: timedelta) -> str:
    """Dipanggil saat login berhasil. Mengembalikan session_id
    baru yang disisipkan sebagai klaim 'sid' di JWT — TIDAK
    melakukan commit, caller (endpoint login) yang commit."""

    session_id = generate_session_id()

    user.active_session_id = session_id
    user.active_session_expires_at = (
        utc_now() + expires_delta
    )

    return session_id


def end_session(user) -> None:
    """Membebaskan slot sesi user ini — dipanggil saat logout
    manual maupun 'Paksa Logout' oleh ADMIN. TIDAK melakukan
    commit, caller yang commit."""

    user.active_session_id = None
    user.active_session_expires_at = None


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_raw_token() -> str:
    return secrets.token_urlsafe(32)


def bump_token_version(user) -> None:
    user.token_version = int(getattr(user, "token_version", 1) or 1) + 1


def issue_refresh_token(db: Session, user, device: str | None = None) -> str:
    raw = generate_raw_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            device=(device or "")[:120] or None,
            expires_at=utc_now() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    return raw


def revoke_all_refresh_tokens(db: Session, user_id: int) -> None:
    now = utc_now()
    (
        db.query(RefreshToken)
        .filter(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .update({"revoked_at": now}, synchronize_session=False)
    )


# ==========================================
# JWT
# ==========================================

def create_access_token(
    data: dict,
    db: Session,
    expires_delta: timedelta | None = None
):
    """
    db WAJIB diisi karena SECRET_KEY sekarang dibaca dinamis dari
    database (lihat get_active_secret_key()), bukan konstanta yang
    di-load sekali saat proses start.
    """

    return _encode_access_token(
        data,
        get_active_secret_key(db),
        expires_delta,
    )


def create_demo_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
):
    if not DEMO_SECRET_KEY:
        raise RuntimeError("DEMO_SECRET_KEY belum dikonfigurasi.")
    return _encode_access_token(data, DEMO_SECRET_KEY, expires_delta)


def _encode_access_token(
    data: dict,
    secret_key: str,
    expires_delta: timedelta | None,
):
    to_encode = data.copy()

    if expires_delta:
        expire = (
            datetime.now(timezone.utc)
            + expires_delta
        )
    else:
        expire = (
            datetime.now(timezone.utc)
            + timedelta(
                minutes=ACCESS_TOKEN_EXPIRE_MINUTES
            )
        )

    to_encode.update({
        "exp": expire
    })

    return jwt.encode(
        to_encode,
        secret_key,
        algorithm=ALGORITHM
    )