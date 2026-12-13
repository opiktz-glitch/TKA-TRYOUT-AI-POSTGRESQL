import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

# Dukung ENV_FILE custom — dipakai terutama saat testing supaya
# tidak menyentuh database production (Neon Tech).
# Contoh: $env:ENV_FILE=".env.test"; python -m unittest discover .
# Kalau ENV_FILE tidak di-set, fallback ke .env seperti biasa.
_env_file = os.environ.get("ENV_FILE", ".env")
load_dotenv(dotenv_path=Path(__file__).resolve().parent / _env_file, override=True)


# ==========================================
# DATABASE — PostgreSQL wajib
# ==========================================
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DEMO_DATABASE_URL = os.getenv("DEMO_DATABASE_URL", "").strip()
DEMO_SECRET_KEY = os.getenv("DEMO_SECRET_KEY", "").strip()
if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL wajib diatur dan harus menunjuk ke database PostgreSQL."
    )

if not DATABASE_URL.startswith(
    ("postgresql://", "postgresql+psycopg2://")
):
    raise ValueError(
        "Database yang didukung hanya PostgreSQL "
        "(gunakan skema postgresql:// atau postgresql+psycopg2://)."
    )

if DEMO_DATABASE_URL and not DEMO_DATABASE_URL.startswith(
    ("postgresql://", "postgresql+psycopg2://")
):
    raise ValueError(
        "DEMO_DATABASE_URL harus menunjuk ke database PostgreSQL."
    )

if DEMO_DATABASE_URL:
    primary_database_user = make_url(DATABASE_URL).username
    demo_database_user = make_url(DEMO_DATABASE_URL).username
    if (
        not primary_database_user
        or not demo_database_user
        or primary_database_user == demo_database_user
    ):
        raise ValueError(
            "DEMO_DATABASE_URL harus memakai pengguna PostgreSQL "
            "yang berbeda dari DATABASE_URL."
        )

if DEMO_SECRET_KEY and (
    len(DEMO_SECRET_KEY) < 32
    or DEMO_SECRET_KEY == os.getenv("SECRET_KEY", "")
):
    raise ValueError(
        "DEMO_SECRET_KEY harus berbeda dari SECRET_KEY dan minimal 32 karakter."
    )

POSTGRES_BACKUP_ENABLED = (
    os.getenv("POSTGRES_BACKUP_ENABLED", "").strip().lower() == "true"
)

SECRET_KEY = os.getenv(
    "SECRET_KEY"
)


ALGORITHM = os.getenv(
    "ALGORITHM",
    "HS256"
)


ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv(
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "60"
    )
)


# ==========================================
# CORS ORIGINS
# ==========================================
# Diambil dari .env, dipisah koma, mis:
#   CORS_ORIGINS=https://tryout.sekolahku.id,https://admin.sekolahku.id
#
# Kalau tidak diisi di .env, fallback ke origin dev lokal
# (Vite default: localhost:5173) supaya `npm run dev` tetap
# jalan tanpa setup tambahan. Saat deploy ke domain asli,
# WAJIB set CORS_ORIGINS di .env server, jangan andalkan
# fallback ini.
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://tryout.pojokberkah.online"
)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in CORS_ORIGINS.split(",")
    if origin.strip()
]
if "https://tryout.pojokberkah.online" not in ALLOWED_ORIGINS:
    ALLOWED_ORIGINS.append("https://tryout.pojokberkah.online")


if not SECRET_KEY:

    raise ValueError(
        "SECRET_KEY belum diatur di .env"
    )


# ==========================================
# OLLAMA (GENERATE SOAL DENGAN AI)
# ==========================================
# Ollama dijalankan lokal di laptop guru/admin.
# Kalau OLLAMA_BASE_URL / OLLAMA_MODEL tidak diisi di .env,
# fallback ke default di bawah ini.
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen2.5:3b"
)

# Model Ollama KHUSUS untuk fitur "Impor Soal dari Gambar" (lihat
# ai_vision.py) -- SENGAJA terpisah dari OLLAMA_MODEL di atas, karena
# model yang bagus untuk generate soal dari teks (mis. qwen2.5:7b)
# belum tentu bisa/pas untuk membaca gambar, dan sebaliknya. Dibiarkan
# kosong secara default (bukan ditebak otomatis) supaya admin yang
# menentukan sendiri model vision mana yang sudah di-`ollama pull`
# di servernya -- lihat get_vision_capability() di ai_vision.py untuk
# pesan error kalau field ini kosong / modelnya belum ter-pull.
OLLAMA_VISION_MODEL = os.getenv(
    "OLLAMA_VISION_MODEL",
    "qwen3-vl:4b-instruct"
)


# ==========================================
# GEMINI (GENERATE SOAL DENGAN AI - CLOUD)
# ==========================================
# Provider AI kedua selain Ollama. Berbeda dengan Ollama, key &
# model Gemini yang SEBENARNYA dipakai aplikasi disimpan di
# database (tabel t_app_setting, lihat routers/settings.py) supaya
# admin bisa ganti-ganti API key dari halaman Pengaturan tanpa
# edit .env atau restart server. Nilai di .env di bawah ini HANYA
# dipakai sebagai fallback kalau admin belum pernah mengisi lewat
# UI sama sekali (mis. saat instalasi awal).
GEMINI_API_KEY = os.getenv(
    "GEMINI_API_KEY",
    ""
)

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

GEMINI_BASE_URL = os.getenv(
    "GEMINI_BASE_URL",
    "https://generativelanguage.googleapis.com/v1beta"
)

# Model CADANGAN (opsional). Dipakai otomatis HANYA kalau model utama
# terus-menerus membalas error sementara dari Google (503 "high
# demand", 500, 502, 504) walau sudah dicoba ulang beberapa kali --
# lihat ai_providers.gemini_post_with_retry(). Kosong = tidak ada
# model cadangan (hanya retry ke model utama). Bisa juga di-override
# lewat t_app_setting (key "ai_provider:GEMINI:fallback_model").
# Model cadangan HARUS mendukung fitur yang sama dengan model utama
# (mis. input gambar kalau dipakai untuk Impor Soal dari Gambar).
GEMINI_FALLBACK_MODEL = os.getenv(
    "GEMINI_FALLBACK_MODEL",
    ""
).strip()

# Provider AI yang aktif secara default ("OLLAMA" atau "GEMINI").
# Sama seperti di atas, ini cuma fallback awal — nilai yang
# sebenarnya dipakai runtime disimpan di t_app_setting supaya bisa
# diganti admin dari UI Pengaturan.
AI_PROVIDER = os.getenv(
    "AI_PROVIDER",
    "OLLAMA"
).strip().upper()

if AI_PROVIDER not in ("OLLAMA", "GEMINI"):
    AI_PROVIDER = "OLLAMA"


# ==========================================
# PORT (UNTUK TAB "JARINGAN" DI PENGATURAN)
# ==========================================
# Cuma dipakai untuk MENAMPILKAN contoh URL yang benar di halaman
# Pengaturan > Jaringan (mis. "http://192.168.1.5:5173"). Mengubah
# nilai di sini TIDAK mengubah port sungguhan yang dipakai uvicorn/
# Vite — itu diatur lewat argumen --port saat menjalankan server.
# Samakan dua-duanya kalau memang menjalankan di port custom.
# Pakai "os.getenv(...) or default", BUKAN "os.getenv(..., default)" —
# kalau .env.example disalin dengan baris "FRONTEND_PORT=" (kosong,
# bukan dihapus), os.getenv dengan argumen kedua tidak akan fallback
# dan int("") akan error. Pola yang sama dipakai di DATABASE_URL di atas.
FRONTEND_PORT = int(os.getenv("FRONTEND_PORT") or "5173")
BACKEND_PORT = int(os.getenv("BACKEND_PORT") or "8000")

# =========================================================
# APP_MODE — dikirim sebagai environment variable oleh run.py
# ("development") atau run_server.py ("server"), supaya frontend
# tahu label mana yang perlu ditampilkan di tab Jaringan halaman
# Pengaturan Admin ("Server lokal / development" vs
# "Server sedang berjalan"). Default "development" kalau backend
# dijalankan manual (misal langsung "uvicorn main:app").
# =========================================================
APP_MODE = os.getenv("APP_MODE") or "development"


# ==========================================
# CORS — IZINKAN JUGA IP JARINGAN LOKAL (LAN/WIFI)
# ==========================================
# Supaya laptop/HP lain di WiFi yang sama bisa membuka frontend
# lewat IP (mis. http://192.168.1.5:5173) dan API-nya TIDAK ditolak
# CORS, tanpa admin perlu mengedit CORS_ORIGINS manual setiap kali
# pindah jaringan / IP berubah (mis. pindah WiFi kampus/rumah/hotspot).
#
# Regex ini HANYA mengizinkan rentang IP privat standar (RFC 1918):
#   - 192.168.x.x
#   - 10.x.x.x
#   - 172.16.x.x - 172.31.x.x
# di port berapa pun, skema http atau https. Alamat publik di
# internet TETAP harus didaftarkan manual lewat CORS_ORIGINS di
# .env — regex ini tidak melonggarkan itu.
CORS_ORIGIN_REGEX = (
    r"^https?://("
    r"192\.168\.\d{1,3}\.\d{1,3}"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
    r")(:\d+)?$"
)


# ==========================================
# EMAIL (GMAIL SMTP), APP URL, & TURNSTILE
# ==========================================
APP_BASE_URL = (
    os.getenv("APP_BASE_URL", "http://localhost:5173").strip().rstrip("/")
    or "http://localhost:5173"
)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or "587")
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
MAIL_FROM = os.getenv("MAIL_FROM", "").strip() or SMTP_USER
SMTP_TIMEOUT_SECONDS = int(os.getenv("SMTP_TIMEOUT_SECONDS", "5") or "5")
SMTP_DAILY_LIMIT = int(os.getenv("SMTP_DAILY_LIMIT", "450") or "450")

REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "14") or "14")

TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "").strip()
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "").strip()

# Daftar IP / CIDR reverse proxy tepercaya (Nginx / Cloudflare / Docker bridge)
# yang diizinkan meneruskan header CF-Connecting-IP / X-Real-IP / X-Forwarded-For.
TRUSTED_PROXIES = [
    entry.strip()
    for entry in os.getenv(
        "TRUSTED_PROXIES",
        "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
    ).split(",")
    if entry.strip()
]
