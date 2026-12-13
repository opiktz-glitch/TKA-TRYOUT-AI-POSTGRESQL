import asyncio
import base64
import hashlib
import json
import logging
import random
import re
import time

import auth
import httpx
from config import (
    AI_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_BASE_URL,
    GEMINI_FALLBACK_MODEL,
    GEMINI_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_VISION_MODEL,
)
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from models import AppSetting
from schemas import ProviderStatus
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


# =========================================================
# REGISTRY PROVIDER AI — GENERIK
#
# Titik pusat semua provider AI (Ollama, Gemini, dst) dipakai
# aplikasi. Tujuannya supaya menambah provider AI baru TIDAK perlu
# mengubah routers/settings.py, routers/questions.py,
# routers/system.py, ATAUPUN frontend — cukup 3 langkah di file
# ini:
#
#   1. Tulis fungsi adapter async:
#        async def call_xxx_provider(prompt: str, db: Session) -> dict
#      Memanggil API provider tsb & mengembalikan dict hasil parse
#      JSON (bentuknya harus sama seperti hasil Ollama/Gemini:
#      {"question_text": ..., "options": [...], "explanation": ...}).
#      Ini SATU-SATUNYA bagian yang wajib ditulis manual, karena
#      setiap provider AI punya format request/response API yang
#      berbeda — tidak ada cara membuatnya otomatis/generik.
#
#   2. Tulis fungsi status async:
#        async def status_xxx_provider(db: Session) -> ProviderStatus
#      Mengecek apakah provider tsb online & terkonfigurasi.
#
#   3. Daftarkan keduanya lewat register_provider(...) di bagian
#      "DAFTARKAN PROVIDER BAWAAN" di bawah.
#
# Setelah didaftarkan, provider baru itu OTOMATIS:
#   - muncul di GET /api/settings/ai-providers
#   - bisa dipilih lewat PUT /api/settings/ai-provider
#   - bisa disimpan API key/model-nya lewat
#     PUT /api/settings/providers/{key}/config
#   - tercek oleh GET /api/settings/ai-status (dipakai frontend
#     untuk trap error di tombol "Tambah Soal AI")
#   - muncul di kartu pilihan provider halaman Pengaturan (karena
#     frontend me-render list ini secara dinamis, bukan hardcode
#     nama provider satu-satu)
# =========================================================


class ProviderDefinition:
    """
    Definisi satu provider AI. `call_fn` dan `status_fn` WAJIB
    fungsi async dengan signature (prompt, db, larger_output=False)
    -> dict dan (db) -> ProviderStatus. `larger_output` diminta
    caller (lihat routers/questions.py -> extract_questions_from_
    document) saat butuh jatah token keluaran lebih besar dari
    generate 1 soal biasa — dipakai fitur "Impor Soal dari
    Dokumen" karena satu chunk bisa berisi BEBERAPA soal sekaligus
    (JSON hasilnya jauh lebih panjang dari generate 1 soal), tidak
    seperti generate_question_ai() yang outputnya selalu 1 soal.

    `extract_chunk_chars` = ukuran potongan teks (karakter) yang
    OPTIMAL untuk provider ini saat memproses dokumen panjang di
    fitur impor soal (lihat ai_providers.get_extract_chunk_chars).
    Provider dengan context window kecil (Ollama lokal) butuh
    potongan kecil supaya tidak melebihi num_ctx; provider dengan
    context window besar (Gemini cloud) sengaja diberi potongan
    BESAR justru untuk MENGURANGI jumlah panggilan API (lebih
    murah & lebih kecil peluang kena rate limit / gagal jaringan
    di tengah proses), bukan karena butuh dibatasi.

    `configurable_base_url` = True kalau provider ini menunjuk ke
    SERVER yang alamatnya bisa berbeda-beda tergantung tempat deploy
    (mis. Ollama — bisa di localhost laptop, container Docker
    terpisah, atau server GPU lain di jaringan/production). Provider
    cloud dengan endpoint tetap (mis. Gemini, selalu ke domain
    Google) TIDAK butuh ini, jadi dibiarkan False. Kalau True,
    `default_base_url` WAJIB diisi — nilai bawaan yang dipakai kalau
    admin belum meng-override lewat Pengaturan.
    """

    def __init__(
        self,
        key: str,
        label: str,
        requires_api_key: bool,
        call_fn,
        status_fn,
        extract_chunk_chars: int,
        configurable_base_url: bool = False,
        default_base_url: str | None = None,
    ):
        self.key = key
        self.label = label
        self.requires_api_key = requires_api_key
        self.extract_chunk_chars = extract_chunk_chars
        self.call_fn = call_fn
        self.status_fn = status_fn
        self.configurable_base_url = configurable_base_url
        self.default_base_url = default_base_url


# Dict biasa (bukan list) supaya lookup by key O(1) & urutan
# pendaftaran tetap terjaga (Python dict mempertahankan urutan
# insert, jadi urutan tampil di UI = urutan register_provider()
# dipanggil di bawah).
PROVIDERS: dict[str, ProviderDefinition] = {}


def register_provider(definition: ProviderDefinition) -> None:
    PROVIDERS[definition.key] = definition


# =========================================================
# HELPER PENYIMPANAN SETTING PER-PROVIDER (generik)
#
# Semua setting (API key, model, provider aktif) disimpan di tabel
# t_app_setting yang sudah ada, dengan skema key
# "ai_provider:{PROVIDER_KEY}:{field}". Skema ini generik — provider
# baru otomatis dapat "ruang" penyimpanan sendiri tanpa perlu bikin
# kolom/tabel baru atau konstanta key baru.
# =========================================================

ACTIVE_PROVIDER_SETTING_KEY = "ai_provider:active"
UNIFIED_SETTING_PREFIX = "ai_unified"

AI_PRESETS: dict[str, dict] = {
    "OLLAMA": {
        "label": "Ollama Lokal",
        "base_url": OLLAMA_BASE_URL,
        "requires_api_key": False,
        "default_model": OLLAMA_MODEL,
        "default_vision_model": OLLAMA_VISION_MODEL,
        "extract_chunk_chars": 2200,
    },
    "GEMINI": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "requires_api_key": True,
        "default_model": GEMINI_MODEL,
        "default_vision_model": "",
        "extract_chunk_chars": 12000,
    },
    "OPENAI": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "requires_api_key": True,
        "default_model": "gpt-4o-mini",
        "default_vision_model": "",
        "extract_chunk_chars": 12000,
    },
    "OPENROUTER": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "requires_api_key": True,
        "default_model": "google/gemini-2.5-flash",
        "default_vision_model": "",
        "extract_chunk_chars": 12000,
    },
    "GROQ": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "requires_api_key": True,
        "default_model": "llama-3.3-70b-versatile",
        "default_vision_model": "",
        "extract_chunk_chars": 8000,
    },
    "CUSTOM": {
        "label": "Custom (OpenAI-Compatible)",
        "base_url": "",
        "requires_api_key": False,
        "default_model": "",
        "default_vision_model": "",
        "extract_chunk_chars": 6000,
    },
}


def _config_key(provider_key: str, field: str) -> str:
    return f"ai_provider:{provider_key}:{field}"


# =========================================================
# ENKRIPSI NILAI SENSITIF (API KEY)
#
# API key provider AI (mis. Gemini) sebelumnya disimpan
# apa adanya (plain-text) di tabel t_app_setting. Kalau
# database bocor/dicuri, semua API key ikut bocor. Field
# yang sensitif sekarang dienkripsi dulu (Fernet, AES
# simetris) sebelum disimpan, dan didekripsi saat dibaca.
#
# Key enkripsi DITURUNKAN dari SECRET_KEY yang aktif (lihat
# auth.get_active_secret_key(), sekarang disimpan di database,
# bisa diganti admin dari Pengaturan > Keamanan) lewat SHA-256 ->
# base64 urlsafe, supaya TIDAK perlu key enkripsi terpisah / setup
# tambahan.
#
# SENGAJA TIDAK di-cache secara global (beda dari versi
# sebelumnya) — karena SECRET_KEY sekarang bisa berubah kapan saja
# saat aplikasi berjalan (admin klik "Simpan"/"Rotasi"), cache
# global akan diam-diam memakai key yang sudah usang sampai server
# di-restart. Overhead menurunkan ulang key setiap panggilan bisa
# diabaikan (jarang dipanggil, hanya saat baca/tulis setting AI).
#
# Konsekuensinya: kalau SECRET_KEY berganti, semua API key yang
# sudah tersimpan tidak akan bisa didekripsi lagi dan admin harus
# memasukkan ulang lewat halaman Pengaturan — ini trade-off yang
# wajar dibanding menyimpan API key plain-text.
# =========================================================


def _get_fernet(db: Session) -> Fernet:

    derived_key = base64.urlsafe_b64encode(
        hashlib.sha256(
            auth.get_active_secret_key(db).encode()
        ).digest()
    )

    return Fernet(derived_key)


def _encrypt(value: str, db: Session) -> str:

    if not value:
        return value

    return _get_fernet(db).encrypt(value.encode()).decode()


def _decrypt(value: str, db: Session) -> str:

    if not value:
        return value

    try:

        return _get_fernet(db).decrypt(value.encode()).decode()

    except InvalidToken:

        # Data lama yang tersimpan SEBELUM enkripsi ditambahkan
        # (masih plain-text), atau SECRET_KEY sudah berganti.
        # Dikembalikan apa adanya supaya key lama tetap terpakai
        # alih-alih membuat aplikasi error total; kalau memang
        # SECRET_KEY berganti, provider akan gagal saat dipakai
        # (401/403 dari Gemini) dan admin akan tahu perlu mengisi
        # ulang API key-nya.
        logger.warning(
            "Gagal mendekripsi setting (kemungkinan data lama "
            "plain-text atau SECRET_KEY berubah) — dipakai apa adanya."
        )

        return value


def get_provider_config(
    db: Session,
    provider_key: str,
    field: str,
    default: str = "",
    encrypted: bool = False,
) -> str:

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == _config_key(provider_key, field))
        .first()
    )

    if setting and setting.value.strip():

        value = setting.value.strip()

        return _decrypt(value, db) if encrypted else value

    return default


def set_provider_config(
    db: Session,
    provider_key: str,
    field: str,
    value: str,
    encrypted: bool = False,
) -> None:

    key = _config_key(provider_key, field)

    stored_value = _encrypt(value, db) if encrypted else value

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == key)
        .first()
    )

    if setting:
        setting.value = stored_value
    else:
        db.add(AppSetting(key=key, value=stored_value))


def delete_provider_config(db: Session, provider_key: str, field: str) -> None:

    db.query(AppSetting).filter(
        AppSetting.key == _config_key(provider_key, field)
    ).delete(synchronize_session=False)


def delete_all_provider_config(db: Session, provider_key: str) -> None:
    """Hapus semua setting milik satu provider (dipakai saat admin
    'Hapus API Key' dari UI)."""

    prefix = f"ai_provider:{provider_key}:"

    db.query(AppSetting).filter(
        AppSetting.key.like(f"{prefix}%")
    ).delete(synchronize_session=False)


def get_active_provider(db: Session) -> str:

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == ACTIVE_PROVIDER_SETTING_KEY)
        .first()
    )

    if setting and setting.value.strip().upper() in PROVIDERS:
        return setting.value.strip().upper()

    if AI_PROVIDER in PROVIDERS:
        return AI_PROVIDER

    # Fallback terakhir: provider pertama yang terdaftar, supaya
    # aplikasi tetap punya provider aktif walau .env salah ketik.
    return next(iter(PROVIDERS))


def set_active_provider(db: Session, provider_key: str) -> None:

    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == ACTIVE_PROVIDER_SETTING_KEY)
        .first()
    )

    if setting:
        setting.value = provider_key
    else:
        db.add(AppSetting(key=ACTIVE_PROVIDER_SETTING_KEY, value=provider_key))


def get_provider_base_url(db: Session, provider_key: str, default: str) -> str:
    """
    Alamat server EFEKTIF untuk provider yang configurable_base_url
    (saat ini: Ollama). Kalau admin belum pernah mengisi override
    lewat Pengaturan, otomatis jatuh ke `default` (nilai dari .env,
    yaitu OLLAMA_BASE_URL — biasanya http://localhost:11434, alamat
    laptop/server itu sendiri). Ini yang membuat setting-nya
    "opsional": tidak diisi = pakai mesin sendiri, diisi = pakai
    server manapun yang ditunjuk.
    """

    return get_provider_config(
        db, provider_key, "base_url", default=default
    ) or default


def validate_base_url(url: str) -> str:
    """
    Validasi ringan alamat server yang diinput admin: wajib diawali
    http:// atau https://, dan tidak boleh cuma skema tanpa host.
    Tanda "/" di akhir dibuang supaya penggabungan
    f"{base_url}/api/tags" dkk tidak pernah menghasilkan "//".
    Melempar HTTPException(400) kalau tidak valid.
    """

    cleaned = url.strip().rstrip("/")

    if not cleaned.lower().startswith(("http://", "https://")):

        raise HTTPException(
            status_code=400,
            detail=(
                "Alamat server harus diawali http:// atau https://, "
                "contoh: http://192.168.1.10:11434"
            )
        )

    host_part = cleaned.split("://", 1)[1]

    if not host_part:

        raise HTTPException(
            status_code=400,
            detail="Alamat server tidak lengkap (tidak ada host setelah skema)."
        )

    return cleaned


def mask_api_key(api_key: str) -> str:
    """Jangan pernah kirim API key penuh balik ke frontend — cukup
    beberapa karakter terakhir supaya admin bisa mengenali key mana
    yang sedang aktif."""

    if not api_key:
        return ""

    if len(api_key) <= 4:
        return "•" * len(api_key)

    return "•" * (len(api_key) - 4) + api_key[-4:]


# =========================================================
# ADAPTER: OLLAMA (lokal, tidak butuh API key)
# =========================================================

async def _fetch_ollama_models(base_url: str) -> tuple[list[str], bool]:

    try:

        async with httpx.AsyncClient(timeout=5.0) as client:

            response = await client.get(f"{base_url}/api/tags")

        response.raise_for_status()

        data = response.json()

        models = [
            item.get("name", "")
            for item in data.get("models", [])
            if item.get("name")
        ]

        return models, True

    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError):

        return [], False


# =========================================================
# PARSING JSON HASIL AI -- DENGAN USAHA PENYELAMATAN
#
# LATAR BELAKANG: meskipun Ollama dipanggil dengan "format": "json"
# dan Gemini dengan responseMimeType "application/json" (keduanya
# MEMAKSA model supaya token yang dipilih selalu membentuk JSON yang
# valid secara grammar), keluarannya TETAP bisa gagal di-parse kalau
# generate terhenti SEBELUM JSON-nya selesai ditutup -- paling sering
# karena jatah token keluaran (num_predict / maxOutputTokens) habis
# duluan, atau (khusus model "reasoning" seperti deepseek-r1/qwen3)
# jatah token habis dipakai untuk "mikir" (thinking) sebelum sempat
# menulis jawaban sungguhan. Hasilnya: JSON separuh jadi, kurung
# tidak lengkap -> json.loads() gagal begitu saja.
#
# AIJsonParseError DIPISAHKAN dari HTTPException error konfigurasi/
# koneksi (Ollama mati, API key salah, dst) supaya caller (proses
# impor dokumen di routers/questions.py) bisa membedakan: kegagalan
# JSON itu soal KUALITAS satu kali generate (kadang berhasil kalau
# dicoba ulang), BUKAN masalah yang pasti akan gagal lagi -- jadi
# bisa di-retry / potongan itu saja yang dilewati, TANPA menghentikan
# SELURUH proses impor dokumen (sebelumnya: satu potongan gagal JSON
# = semua potongan lain ikut batal diproses, meskipun dokumennya
# cuma 1 potongan seperti yang dialami Akmal -- hasilnya nihil sama
# sekali).
# =========================================================

class AIJsonParseError(HTTPException):
    """
    HTTPException status 502 KHUSUS untuk kegagalan parsing JSON
    dari keluaran AI. Tetap subclass HTTPException (bukan Exception
    polos) supaya endpoint LAIN yang memanggil call_active_provider
    tanpa penanganan khusus (ai-generate, ai-explanation, dst) tetap
    dapat response error yang rapi seperti sebelumnya. Caller yang
    MAU membedakan (proses impor dokumen) tinggal except
    AIJsonParseError SEBELUM except HTTPException biasa.
    """


def _salvage_json_object(content: str) -> str | None:
    """
    Langkah penyelamatan PERTAMA (paling murah): buang pembungkus
    markdown ```json ... ``` kalau ada, lalu potong ke rentang
    karakter pertama '{'/'[' sampai TERAKHIR '}'/']' yang ada di
    teks -- membuang teks pembuka/penutup di luar JSON-nya (mis.
    kalimat basa-basi yang kadang tetap diselipkan model meskipun
    sudah diminta JSON murni). Mengembalikan None kalau memang tidak
    ada tanda-tanda JSON sama sekali (mis. content kosong).
    """

    if not content or not content.strip():
        return None

    text = content.strip()

    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"```\s*$", "", text)
        text = text.strip()

    start_candidates = [
        i for i in (text.find("{"), text.find("[")) if i != -1
    ]

    if not start_candidates:
        return None

    start = min(start_candidates)

    end_candidates = [
        i for i in (text.rfind("}"), text.rfind("]")) if i != -1
    ]

    end = max(end_candidates) if end_candidates else len(text) - 1

    return text[start:end + 1]


def _attempt_close_truncated_json(text: str) -> str:
    """
    Langkah penyelamatan KEDUA (dicoba kalau langkah pertama masih
    gagal di-parse): tutup kurung `{`/`[` dan tanda kutip string
    yang masih "menggantung" di akhir teks -- kasus paling umum
    untuk JSON yang kepotong di tengah generate. Hasilnya BELUM
    TENTU isinya utuh (bagian yang betul-betul terpotong tetap
    hilang), tapi strukturnya jadi valid JSON -- lebih baik dapat
    SEBAGIAN soal daripada kehilangan SEMUA soal di potongan itu
    gara-gara satu karakter penutup yang hilang.
    """

    stack: list[str] = []
    in_string = False
    escaped = False

    for ch in text:

        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()

    result = text

    if in_string:
        result += '"'

    # Buang koma gantung sebelum kurung penutup ditambahkan --
    # ",]" atau ",}" bukan JSON yang valid.
    result = re.sub(r",\s*$", "", result)

    closers = {"{": "}", "[": "]"}

    for opener in reversed(stack):
        result += closers[opener]

    return result


def _parse_ai_json(content: str, provider_name: str) -> dict:
    """
    Titik masuk tunggal untuk parsing JSON dari keluaran mentah AI
    (field "content" Ollama / gabungan "text" Gemini), dipakai KEDUA
    provider supaya perilakunya konsisten. Mencoba beberapa lapis
    (mentah apa adanya -> hasil _salvage_json_object ->  hasil
    _attempt_close_truncated_json) sebelum benar-benar menyerah.
    Melempar AIJsonParseError (lihat docstring-nya) kalau semua
    percobaan gagal, dengan cuplikan mentahnya dicatat ke log supaya
    developer bisa lihat sebenarnya keluaran AI-nya seperti apa
    (pesan error ke guru sengaja tidak menyertakan JSON mentah --
    tidak berguna & cuma bikin bingung).
    """

    attempts = [content]

    salvaged = _salvage_json_object(content)

    if salvaged is not None and salvaged != content:

        attempts.append(salvaged)

        closed = _attempt_close_truncated_json(salvaged)

        if closed != salvaged:
            attempts.append(closed)

    for attempt in attempts:

        try:
            return json.loads(attempt, strict=False)
        except (json.JSONDecodeError, TypeError):
            continue

    logger.warning(
        "Gagal mem-parsing JSON dari %s setelah semua usaha "
        "penyelamatan. Cuplikan mentah (maks 500 karakter): %r",
        provider_name,
        (content or "")[:500],
    )

    raise AIJsonParseError(
        status_code=502,
        detail=(
            f"Hasil AI ({provider_name}) tidak berupa JSON yang valid. "
            "Coba generate ulang."
        )
    )


async def _collect_ollama_stream(
    client: httpx.AsyncClient, url: str, payload: dict
) -> str:
    """
    Kirim request /api/chat ke Ollama dengan stream=True, kumpulkan
    potongan teks (message.content) sampai selesai, lalu kembalikan
    sebagai SATU string -- sama persis dengan hasil
    response.json()["message"]["content"] pada versi non-streaming,
    jadi kode parsing sesudahnya tidak berubah.

    Kenapa streaming: Ollama mengirim potongan token begitu tersedia,
    sehingga jalur koneksi (tunnel/proxy seperti Cloudflare Quick
    Tunnel) tidak "diam" lama menunggu jawaban penuh -- penyebab umum
    koneksi diputus sepihak di tengah proses. Kecepatan generate itu
    sendiri TIDAK berubah; yang membaik adalah kestabilan koneksi.

    Jenis error yang dilempar (httpx.ConnectError, TimeoutException,
    ReadError, dst) SAMA dengan versi sebelumnya, jadi blok except di
    pemanggil tetap berlaku. Catatan: timeout "read" httpx pada
    streaming berarti "berapa lama boleh TANPA data masuk", bukan
    total durasi request.
    """

    parts: list[str] = []

    async with client.stream(
        "POST", url, json={**payload, "stream": True}
    ) as response:

        # Pada respons streaming, body error belum dibaca. Baca dulu
        # supaya exc.response.text di blok HTTPStatusError pemanggil
        # tidak melempar ResponseNotRead.
        if response.status_code >= 400:
            await response.aread()

        response.raise_for_status()

        async for line in response.aiter_lines():

            if not line.strip():
                continue

            try:
                chunk = json.loads(line)
            except json.JSONDecodeError:
                continue

            # Ollama bisa mengirim error di tengah stream sebagai
            # {"error": "..."} dengan status HTTP tetap 200.
            if chunk.get("error"):
                raise HTTPException(
                    status_code=502,
                    detail="Ollama mengembalikan error: "
                    + str(chunk["error"])[:200],
                )

            parts.append(chunk.get("message", {}).get("content", ""))

            if chunk.get("done"):
                break

    return "".join(parts)


async def call_ollama_provider(
    prompt: str, db: Session, larger_output: bool = False
) -> dict:

    base_url = get_provider_base_url(db, "OLLAMA", default=OLLAMA_BASE_URL)

    model = get_provider_config(
        db, "OLLAMA", "model", default=OLLAMA_MODEL
    ) or OLLAMA_MODEL

    # `larger_output=True` dipakai fitur impor soal dari dokumen:
    # satu chunk teks bisa menghasilkan BEBERAPA soal sekaligus,
    # jadi butuh jatah num_predict (token keluaran) yang jauh lebih
    # besar dari generate 1 soal biasa. num_ctx (total jatah token,
    # input+output digabung) ikut dinaikkan proporsional — kalau
    # cuma num_predict yang dinaikkan tanpa num_ctx, jatah untuk
    # TEKS INPUT justru makin sempit.
    #
    # Nilai num_predict SEBELUMNYA (1200) terlalu kecil: satu chunk
    # (maks ~4000 karakter, lihat extract_chunk_chars OLLAMA di
    # register_provider()) bisa berisi beberapa soal + opsi +
    # penjelasan sekaligus, dan JSON hasilnya bisa dengan mudah
    # butuh lebih dari 1200 token. Kalau generate kena batas
    # num_predict SEBELUM JSON selesai ditutup, hasilnya JSON
    # SETENGAH JADI (kurung tidak lengkap) -> gagal di-parse ->
    # error "Hasil AI (Ollama) tidak berupa JSON yang valid" padahal
    # Ollama-nya sendiri berhasil merespons dengan normal. num_ctx
    # dinaikkan mengikuti (1333 token perkiraan untuk chunk 4000
    # karakter + ~500 token instruksi prompt + 3000 token jatah
    # output = butuh muat sampai ~4800 token, num_ctx 6144 memberi
    # ruang lebih).
    num_predict = 3000 if larger_output else 600
    num_ctx = 6144 if larger_output else 2048

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "format": "json",
        "stream": True,
        # Ollama otomatis melepas model dari memori setelah idle
        # (default 5 menit). keep_alive membuat model tetap di
        # memori lebih lama supaya generate berikutnya tidak perlu
        # nunggu load ulang dari disk.
        "keep_alive": "30m",
        # Matikan mode "thinking"/reasoning kalau model yang dipakai
        # mendukungnya (mis. deepseek-r1, qwen3, gpt-oss). Model
        # begini SECARA DEFAULT sering menghabiskan sebagian besar
        # (bahkan seluruh) jatah num_predict untuk "mikir" dulu
        # sebelum menulis jawaban JSON sungguhan -- kalau jatahnya
        # habis duluan di fase mikir ini, field "content" hasilnya
        # kosong/separuh jadi sama sekali, dan json.loads() gagal
        # (persis error "Hasil AI (Ollama) tidak berupa JSON yang
        # valid" yang dialami guru). Field ini diabaikan begitu saja
        # oleh model yang TIDAK mendukung thinking, jadi aman
        # disertakan selalu.
        "think": False,
        "options": {
            # Batas keras jumlah token keluaran, supaya waktu
            # generate lebih terprediksi.
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        },
    }

    # temperature 0 (greedy) KHUSUS impor dokumen (larger_output=True):
    # tugasnya menyalin soal APA ADANYA, bukan berkreasi. Tanpa ini
    # Ollama memakai temperature bawaan model (umumnya ~0.8) yang bikin
    # teks soal bisa berubah dan JSON lebih sering meleset. Generate
    # soal baru (larger_output=False) SENGAJA tidak diubah.
    if larger_output:
        payload["options"]["temperature"] = 0

    # num_ctx yang lebih besar butuh lebih banyak waktu komputasi
    # (terutama di laptop tanpa GPU khusus, atau Ollama yang diakses
    # dari komputer lain lewat jaringan), jadi timeout HTTP ikut
    # dilonggarkan supaya panggilan larger_output tidak keburu
    # dianggap timeout padahal Ollama masih memproses secara wajar.
    # SENGAJA masih di bawah timeout frontend untuk endpoint yang
    # sama (280 detik, lihat processDocumentChunk di
    # frontend/src/services/api.js) supaya backend sempat mengirim
    # HTTPException 504 dengan pesan yang jelas duluan, bukan malah
    # browser yang mengabort request tanpa pesan spesifik.
    request_timeout = 260.0 if larger_output else 120.0

    try:

        async with httpx.AsyncClient(timeout=request_timeout) as client:

            # Streaming: lihat penjelasan di _collect_ollama_stream.
            content = await _collect_ollama_stream(
                client, f"{base_url}/api/chat", payload
            )

    except httpx.ConnectError:

        raise HTTPException(
            status_code=503,
            detail=(
                f"Tidak dapat terhubung ke Ollama di {base_url}. "
                "Pastikan Ollama sudah berjalan di alamat tsb (buka "
                "aplikasi Ollama atau jalankan 'ollama serve' di server "
                f"tujuan), dan model '{model}' sudah di-pull "
                f"('ollama pull {model}'). Kalau alamat ini baru saja "
                "diubah dari Pengaturan, periksa kembali apakah "
                "alamatnya benar."
            )
        )

    except httpx.TimeoutException:

        raise HTTPException(
            status_code=504,
            detail=(
                "AI (Ollama) terlalu lama merespons (lebih dari "
                f"{int(request_timeout // 60)} menit). Coba lagi, atau "
                "gunakan model Ollama yang lebih ringan."
            )
        )

    # -----------------------------------------------------------
    # KONEKSI TERPUTUS DI TENGAH JALAN (bukan gagal connect di awal,
    # bukan timeout habis dari sisi kita) -- request SUDAH terkirim
    # dan sempat diterima, tapi koneksinya diputus paksa sebelum
    # respons selesai diterima. Paling sering terjadi kalau base_url
    # lewat tunnel (Cloudflare Quick Tunnel, ngrok, dll) yang
    # menutup koneksi idle/panjang secara sepihak -- gejalanya di
    # log cloudflared muncul sebagai "context canceled".
    #
    # SENGAJA ditangani terpisah dari except Exception generik di
    # process_document_chunk (routers/questions.py): tanpa ini,
    # error jenis ini lolos sampai ke sana dan HANYA membuat chunk
    # dilewati diam-diam (skipped_count) tanpa guru tahu SAMA SEKALI
    # kenapa soalnya hilang -- padahal akar masalahnya jelas & bisa
    # ditindaklanjuti (bukan sekadar "AI ngaco sekali", yang memang
    # wajar di-retry otomatis).
    # -----------------------------------------------------------

    except (httpx.RemoteProtocolError, httpx.ReadError):

        raise HTTPException(
            status_code=502,
            detail=(
                f"Koneksi ke Ollama di {base_url} terputus di tengah "
                "proses, sebelum jawabannya selesai diterima. Server "
                "Ollama kemungkinan masih memproses dengan normal -- "
                "yang putus adalah JALUR KONEKSINYA, sering terjadi "
                "kalau memakai tunnel gratis (mis. Cloudflare Quick "
                "Tunnel/ngrok) untuk permintaan yang makan waktu lama. "
                "Coba lagi, gunakan model yang lebih ringan/cepat "
                "supaya prosesnya lebih singkat, atau pakai tunnel "
                "yang lebih stabil (mis. Cloudflare Named Tunnel)."
            )
        )

    # Fallback terakhir untuk error jaringan httpx lain yang belum
    # ditangani secara spesifik di atas (mis. ProxyError,
    # WriteError) -- supaya TIDAK ADA kegagalan koneksi yang lolos
    # sampai jadi "chunk dilewati tanpa pesan" di layer router.
    except httpx.RequestError as exc:

        raise HTTPException(
            status_code=502,
            detail=(
                f"Gagal berkomunikasi dengan Ollama di {base_url}: "
                f"{exc.__class__.__name__}. Periksa koneksi/alamat "
                "Ollama-nya, lalu coba lagi."
            )
        )

    except httpx.HTTPStatusError as exc:

        raise HTTPException(
            status_code=502,
            detail="Ollama mengembalikan error: " + exc.response.text[:200]
        )

    return _parse_ai_json(content, "Ollama")


async def status_ollama_provider(db: Session) -> ProviderStatus:

    base_url = get_provider_base_url(db, "OLLAMA", default=OLLAMA_BASE_URL)

    installed_models, reachable = await _fetch_ollama_models(base_url)

    model = get_provider_config(
        db, "OLLAMA", "model", default=OLLAMA_MODEL
    ) or OLLAMA_MODEL

    # Model vision TERPISAH (lihat ai_vision.py) -- dibiarkan "" kalau
    # admin belum pernah mengisinya sama sekali, BUKAN ikut fallback
    # ke `model` teks di atas, karena model teks belum tentu bisa
    # baca gambar.
    vision_model = get_provider_config(
        db, "OLLAMA", "vision_model", default=OLLAMA_VISION_MODEL
    ) or OLLAMA_VISION_MODEL

    detail = None

    if not reachable:
        detail = f"Ollama tidak terdeteksi berjalan di {base_url}"
    elif not installed_models:
        # Reachable tapi belum ada satupun model ter-pull. Beda
        # kasus dari "model tertentu belum di-pull" di bawah, jadi
        # pesannya dibuat lebih eksplisit supaya admin tahu daftar
        # model kosong, bukan cuma model yang diinginkan yang hilang.
        detail = (
            f"Belum ada model ter-pull di Ollama. Jalankan "
            f"'ollama pull {model}' terlebih dahulu."
        )
    elif not any(
        model in installed for installed in installed_models
    ):
        detail = f"Model '{model}' belum di-pull di Ollama"

    return ProviderStatus(
        provider="OLLAMA",
        label="Ollama (lokal)",
        requires_api_key=False,
        configured=True,  # Ollama selalu "terkonfigurasi" (lokal, tanpa key)
        online=reachable,
        model=model,
        detail=detail,
        masked_key=None,
        configurable_base_url=True,
        base_url=base_url,
        default_base_url=OLLAMA_BASE_URL,
        vision_model=vision_model,
    )


# =========================================================
# ADAPTER: GEMINI (cloud, butuh API key)
# =========================================================

async def check_gemini_key(api_key: str) -> tuple[bool, str | None]:
    """
    Validasi ringan: panggil endpoint ListModels Gemini. Dipakai
    baik untuk status dashboard maupun validasi saat admin
    menyimpan key baru lewat Pengaturan.
    """

    if not api_key:
        return False, "API key Gemini belum diisi"

    try:

        async with httpx.AsyncClient(timeout=8.0) as client:

            response = await client.get(
                f"{GEMINI_BASE_URL}/models",
                headers={"x-goog-api-key": api_key},
            )

        if response.status_code == 200:
            return True, None

        if response.status_code in (400, 401, 403):
            return False, "API key Gemini tidak valid atau ditolak Google"

        return False, f"Gemini membalas status {response.status_code}"

    except httpx.TimeoutException:
        return False, "Tidak dapat menghubungi Gemini (timeout)"

    except httpx.ConnectError:
        return False, "Tidak dapat menghubungi Gemini (periksa koneksi internet)"

    except Exception:
        # Exception tak terduga (bukan timeout/connect error yang
        # sudah ditangani di atas) — dicatat ke log server supaya
        # bisa didiagnosis, tapi pesan ke user tetap generik supaya
        # tidak membocorkan detail internal.
        logger.exception("Gagal memeriksa API key Gemini")
        return False, "Gagal menghubungi Gemini"


# =========================================================
# RETRY OTOMATIS UNTUK ERROR SEMENTARA GEMINI
#
# LATAR BELAKANG: Gemini kadang membalas HTTP 503 UNAVAILABLE
# ("This model is currently experiencing high demand. Spikes in
# demand are usually temporary") -- server Google sedang penuh,
# BUKAN salah API key / prompt / kode aplikasi. Google sendiri
# menyarankan coba lagi. Sebelumnya satu kali 503 langsung dianggap
# gagal permanen -> proses impor dokumen/gambar berhenti total.
#
# Sekarang: error 500/502/503/504 dicoba ulang otomatis dengan jeda
# bertambah (+ jitter, hormati header Retry-After kalau ada). Kalau
# model utama tetap gagal DAN admin mengisi model cadangan
# (GEMINI_FALLBACK_MODEL / setting "fallback_model"), model cadangan
# dicoba beberapa kali juga.
#
# SENGAJA TIDAK di-retry: 400/401/403 (key/permintaan salah -- pasti
# gagal lagi), 429 (kuota habis -- retry singkat percuma & malah
# memperparah), dan timeout (satu percobaan saja sudah memakan
# waktu panjang; retry akan melewati batas timeout frontend).
# =========================================================

GEMINI_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

# Jeda (detik) sebelum percobaan ke-2, ke-3, ke-4 pada model utama
# (total 4 percobaan), dan sebelum percobaan ke-2 pada model cadangan.
GEMINI_RETRY_DELAYS = (3.0, 8.0, 15.0)
GEMINI_FALLBACK_RETRY_DELAYS = (4.0,)

# Setelah total waktu lewat batas ini, TIDAK memulai retry baru.
GEMINI_RETRY_BUDGET_SECONDS = 200.0

# Batas keras satu panggilan (termasuk semua retry). Sengaja di
# bawah timeout frontend processDocumentChunk (280 detik) supaya
# backend sempat mengirim pesan error yang jelas duluan.
GEMINI_HARD_LIMIT_SECONDS = 250.0


def _retry_after_seconds(response: httpx.Response) -> float | None:

    raw = response.headers.get("retry-after")

    if not raw:
        return None

    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


async def gemini_post_with_retry(
    model: str,
    api_key: str,
    payload: dict,
    timeout: float,
    fallback_model: str = "",
) -> httpx.Response:
    """
    POST ke :generateContent Gemini dengan retry otomatis untuk
    error sementara (lihat penjelasan di atas). Mengembalikan
    response sukses (2xx). Kalau semua percobaan gagal, melempar
    httpx.HTTPStatusError TERAKHIR (jadi blok except pemanggil tetap
    berlaku). httpx.ConnectError / TimeoutException diteruskan apa
    adanya tanpa retry.
    """

    started = time.monotonic()

    models = [model]

    if fallback_model and fallback_model != model:
        models.append(fallback_model)

    last_error: httpx.HTTPStatusError | None = None

    for index, current_model in enumerate(models):

        delays = GEMINI_RETRY_DELAYS if index == 0 else GEMINI_FALLBACK_RETRY_DELAYS

        for attempt in range(len(delays) + 1):

            elapsed = time.monotonic() - started

            if last_error is not None and elapsed >= GEMINI_RETRY_BUDGET_SECONDS:
                raise last_error

            attempt_timeout = min(
                timeout, max(20.0, GEMINI_HARD_LIMIT_SECONDS - elapsed)
            )

            try:

                async with httpx.AsyncClient(timeout=attempt_timeout) as client:

                    response = await client.post(
                        f"{GEMINI_BASE_URL}/models/{current_model}:generateContent",
                        headers={"x-goog-api-key": api_key},
                        json=payload,
                    )

                response.raise_for_status()

                if index > 0:
                    logger.warning(
                        "Gemini: model utama '%s' sibuk, berhasil memakai "
                        "model cadangan '%s'.", model, current_model,
                    )

                return response

            except httpx.HTTPStatusError as exc:

                if exc.response.status_code not in GEMINI_RETRYABLE_STATUS:
                    raise

                last_error = exc

                logger.warning(
                    "Gemini model '%s' membalas HTTP %s (percobaan %s/%s).",
                    current_model,
                    exc.response.status_code,
                    attempt + 1,
                    len(delays) + 1,
                )

                if attempt >= len(delays):
                    break  # jatah model ini habis -> model cadangan / menyerah

                delay = _retry_after_seconds(exc.response)

                if exc.response.status_code == 429:
                    # Spesifik untuk 429 (kuota habis/3 RPM), harus tunggu minimal 60 detik.
                    # Kita set 65 detik agar aman dari jeda reset kuota AI Studio.
                    delay = 65.0
                    logger.info("Gemini HTTP 429 (Batas Kuota) terdeteksi. Aplikasi otomatis menunggu %s detik...", delay)
                else:
                    if delay is None:
                        delay = delays[attempt]
                    delay = min(delay, 20.0) + random.uniform(0.0, 1.5)

                if (time.monotonic() - started) + delay >= GEMINI_RETRY_BUDGET_SECONDS:
                    break

                await asyncio.sleep(delay)

    assert last_error is not None
    raise last_error


def gemini_error_detail(status_code: int) -> str | None:
    """
    Pesan error ramah (bahasa Indonesia) untuk status Gemini yang
    sering terjadi tapi tidak dijelaskan oleh JSON mentah dari
    Google. Mengembalikan None untuk status lain (pemanggil pakai
    pesan bawaannya sendiri).
    """

    if status_code in GEMINI_RETRYABLE_STATUS:
        return (
            f"Server Gemini sedang sibuk/kelebihan permintaan (HTTP "
            f"{status_code}). Sudah dicoba ulang otomatis beberapa kali "
            "tapi belum berhasil -- ini masalah di sisi Google, bukan di "
            "dokumen/aplikasi. Tunggu beberapa menit lalu coba lagi, atau "
            "ganti model Gemini / provider di Pengaturan > AI."
        )

    if status_code == 429:
        return (
            "Batas kuota Gemini (3 Permintaan per Menit atau 10.000 Token per Menit) telah melampaui batas maksimal. "
            "Sistem sudah mencoba menunggu otomatis, namun antrean masih terlalu penuh. "
            "Harap tunggu sekitar 1-2 menit sebelum mengulangi proses ini, atau gunakan API Key berbayar."
        )

    return None


async def call_gemini_provider(
    prompt: str, db: Session, larger_output: bool = False
) -> dict:

    api_key = get_provider_config(
        db, "GEMINI", "api_key", default=GEMINI_API_KEY, encrypted=True
    )

    model = get_provider_config(
        db, "GEMINI", "model", default=GEMINI_MODEL
    ) or "gemini-3.5-flash-lite"

    if not api_key:

        raise HTTPException(
            status_code=503,
            detail=(
                "API key Gemini belum diatur. Hubungi admin untuk "
                "mengisinya di halaman Pengaturan > AI."
            )
        )

    # `larger_output=True` dipakai fitur impor soal dari dokumen —
    # satu chunk teks (chunk Gemini sengaja dibuat BESAR, lihat
    # extract_chunk_chars di register_provider() di bawah) bisa
    # menghasilkan cukup banyak soal sekaligus dalam satu respons
    # JSON, jauh lebih panjang dari generate 1 soal biasa. Context
    # window Gemini sendiri sangat besar jadi TIDAK perlu
    # dikhawatirkan seperti Ollama — di sini murni soal jatah
    # output saja.
    max_output_tokens = 4000 if larger_output else 800

    payload = {
        "contents": [
            {"parts": [{"text": prompt}]}
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": max_output_tokens,
        },
    }

    # Chunk besar (larger_output) wajar makan waktu lebih lama
    # diproses & jawabannya lebih panjang untuk dikirim balik,
    # jadi timeout HTTP ikut dilonggarkan.
    request_timeout = 150.0 if larger_output else 60.0

    fallback_model = get_provider_config(
        db, "GEMINI", "fallback_model", default=GEMINI_FALLBACK_MODEL
    )

    try:

        logger.info("Mengirim permintaan ke AI Gemini (Model: %s) mematuhi batas 3 RPM dan 10k TPM...", model)

        # Retry otomatis untuk 429/500/502/503/504 (+ model cadangan kalau
        # diisi) -- lihat gemini_post_with_retry().
        response = await gemini_post_with_retry(
            model=model,
            api_key=api_key,
            payload=payload,
            timeout=request_timeout,
            fallback_model=fallback_model,
        )

    except httpx.ConnectError:

        raise HTTPException(
            status_code=503,
            detail=(
                "Tidak dapat terhubung ke Gemini. Periksa koneksi internet "
                "server, atau hubungi admin untuk memeriksa Pengaturan AI."
            )
        )

    except httpx.TimeoutException:

        raise HTTPException(
            status_code=504,
            detail="Gemini terlalu lama merespons. Coba lagi beberapa saat lagi."
        )

    except httpx.HTTPStatusError as exc:

        if exc.response.status_code in (400, 401, 403):

            raise HTTPException(
                status_code=502,
                detail=(
                    "Gemini menolak permintaan (API key tidak valid/expired "
                    "atau kuota habis). Hubungi admin untuk memeriksa API "
                    "key Gemini di halaman Pengaturan."
                )
            )

        friendly = gemini_error_detail(exc.response.status_code)

        raise HTTPException(
            status_code=502,
            detail=friendly
            or "Gemini mengembalikan error: " + exc.response.text[:200]
        )

    data = response.json()

    candidates = data.get("candidates") or []

    if not candidates:

        raise HTTPException(
            status_code=502,
            detail=(
                "Gemini tidak menghasilkan jawaban (kemungkinan konten "
                "ditolak filter keamanan). Coba ubah materi/instruksi lalu "
                "generate ulang."
            )
        )

    parts = candidates[0].get("content", {}).get("parts", [])

    content = "".join(
        part.get("text", "") for part in parts if isinstance(part, dict)
    )

    return _parse_ai_json(content, "Gemini")


async def status_gemini_provider(db: Session) -> ProviderStatus:

    api_key = get_provider_config(
        db, "GEMINI", "api_key", default=GEMINI_API_KEY, encrypted=True
    )

    model = get_provider_config(
        db, "GEMINI", "model", default=GEMINI_MODEL
    ) or "gemini-3.5-flash-lite"

    if not api_key:

        return ProviderStatus(
            provider="GEMINI",
            label="Google Gemini (cloud)",
            requires_api_key=True,
            configured=False,
            online=False,
            model=model,
            detail="API key Gemini belum diatur",
            masked_key=None,
        )

    online, detail = await check_gemini_key(api_key)

    return ProviderStatus(
        provider="GEMINI",
        label="Google Gemini (cloud)",
        requires_api_key=True,
        configured=True,
        online=online,
        model=model,
        detail=detail,
        masked_key=mask_api_key(api_key),
    )


# =========================================================
# DAFTARKAN PROVIDER BAWAAN
#
# Untuk nambah provider baru, salin pola di atas (adapter + status
# function), lalu tambahkan satu baris register_provider(...) lagi
# di sini. TIDAK ADA file lain yang perlu diubah.
# =========================================================

register_provider(ProviderDefinition(
    key="OLLAMA",
    label="Ollama (lokal)",
    requires_api_key=False,
    call_fn=call_ollama_provider,
    status_fn=status_ollama_provider,
    # Kecil karena context window Ollama lokal (num_ctx) terbatas
    # — lihat penjelasan lengkap di call_ollama_provider().
    #
    # SEMPAT dinaikkan ke 4000 (mengurangi jumlah panggilan AI per
    # dokumen), tapi ini TERBUKTI membuat error "Hasil AI (Ollama)
    # tidak berupa JSON yang valid" jadi sering muncul untuk model
    # 7B seperti qwen2.5:7b -- makin banyak soal yang dijejalkan ke
    # satu potongan, makin panjang & rumit JSON yang harus
    # dihasilkan model SEKALIGUS tanpa putus, dan model sekecil 7B
    # parameter jauh lebih gampang "kepeleset" (salah kurung/kutip,
    # atau kehabisan num_predict di tengah) untuk output sepanjang
    # itu dibanding model besar seperti Gemini. Dikembalikan ke 2200
    # (nilai DEFAULT_EXTRACT_CHUNK_CHARS yang memang didesain aman
    # untuk Ollama lokal, lihat dokumentasinya) -- konsekuensinya
    # jumlah panggilan AI per dokumen jadi lebih banyak (lebih
    # lambat), tapi jauh lebih andal berhasil per panggilannya.
    extract_chunk_chars=2200,
    # Alamat server Ollama BISA diarahkan admin lewat Pengaturan (mis.
    # ke server GPU terpisah saat production), bukan cuma localhost.
    # default_base_url = OLLAMA_BASE_URL dari .env (default bawaan
    # http://localhost:11434 kalau .env tidak mengisi) dipakai kalau
    # admin belum pernah mengisi override.
    configurable_base_url=True,
    default_base_url=OLLAMA_BASE_URL,
))

register_provider(ProviderDefinition(
    key="GEMINI",
    label="Google Gemini (cloud)",
    requires_api_key=True,
    call_fn=call_gemini_provider,
    status_fn=status_gemini_provider,
    # SENGAJA besar (bukan kecil) — context window Gemini sangat
    # longgar, jadi potongan besar dipakai untuk MENGURANGI jumlah
    # panggilan API per dokumen: lebih murah (instruksi prompt
    # tidak diulang-ulang per potongan kecil) dan lebih kecil
    # peluang kena rate limit / gagal jaringan di tengah proses.
    extract_chunk_chars=20000,
))


# =========================================================
# FUNGSI PUBLIK — dipakai routers/settings.py, questions.py,
# system.py. Ini satu-satunya "pintu masuk" yang perlu di-import
# router lain, supaya logika multi-provider tetap terpusat di
# file ini.
# =========================================================

async def list_provider_statuses(db: Session) -> list[ProviderStatus]:
    return [
        await definition.status_fn(db)
        for definition in PROVIDERS.values()
    ]


async def get_provider_status(db: Session, provider_key: str) -> ProviderStatus:

    definition = PROVIDERS.get(provider_key)

    if not definition:
        raise HTTPException(
            status_code=400,
            detail=f"Provider AI '{provider_key}' tidak dikenal."
        )

    return await definition.status_fn(db)


async def call_active_provider(
    prompt: str, db: Session, larger_output: bool = False
) -> dict:

    if is_unified_configured(db):
        return await call_openai_compatible(prompt, db, larger_output=larger_output)

    active_key = get_active_provider(db)

    definition = PROVIDERS.get(active_key)

    if not definition:

        raise HTTPException(
            status_code=503,
            detail="Tidak ada provider AI yang terdaftar/aktif."
        )

    return await definition.call_fn(prompt, db, larger_output=larger_output)


# Dipakai kalau, karena suatu hal, tidak ada provider aktif yang
# valid terdeteksi (mestinya jarang terjadi karena
# extract_questions_from_document sudah mengecek status AI lebih
# dulu) — nilai konservatif ala Ollama, supaya tetap aman dipakai
# provider mana pun kalau sampai kejadian.
DEFAULT_EXTRACT_CHUNK_CHARS = 2200


def get_extract_chunk_chars(db: Session) -> int:
    """
    Ukuran potongan teks (karakter) yang OPTIMAL untuk provider AI
    yang SEDANG AKTIF, dipakai fitur "Impor Soal dari Dokumen"
    (routers/questions.py) saat memecah dokumen panjang jadi
    beberapa chunk. Lihat komentar `extract_chunk_chars` di
    ProviderDefinition untuk alasan tiap provider punya angka
    berbeda.
    """

    if is_unified_configured(db):
        cfg = get_unified_ai_config(db)
        return cfg["extract_chunk_chars"]

    active_key = get_active_provider(db)

    definition = PROVIDERS.get(active_key)

    if not definition:
        return DEFAULT_EXTRACT_CHUNK_CHARS

    return definition.extract_chunk_chars


# =========================================================
# KONFIGURASI & KLIEN AI TUNGGAL (OPENAI-COMPATIBLE)
# =========================================================

def _unified_key(field: str) -> str:
    return f"{UNIFIED_SETTING_PREFIX}:{field}"


def _get_unified_raw(db: Session, field: str, encrypted: bool = False) -> str:
    row = db.query(AppSetting).filter(AppSetting.key == _unified_key(field)).first()
    if not row or not row.value:
        return ""
    if encrypted:
        return _decrypt(row.value, db)
    return row.value


def _set_unified_raw(
    db: Session, field: str, value: str, encrypt: bool = False
) -> None:
    key = _unified_key(field)
    stored = _encrypt(value, db) if encrypt else value
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row:
        row.value = stored
    else:
        db.add(AppSetting(key=key, value=stored))


def _delete_unified_raw(db: Session, field: str) -> None:
    db.query(AppSetting).filter(AppSetting.key == _unified_key(field)).delete()


def is_unified_configured(db: Session) -> bool:
    return _get_unified_raw(db, "configured") == "1"


def normalize_openai_base_url(base_url: str, preset: str = "CUSTOM") -> str:
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if preset == "OLLAMA" or cleaned.endswith(":11434"):
        if not cleaned.endswith("/v1"):
            return f"{cleaned}/v1"
    return cleaned


def get_unified_ai_config(db: Session) -> dict:
    """
    Membaca konfigurasi AI aktif tunggal. Jika sesi saat ini membawa override
    BYOK pribadi (`db.info["ai_config_override"]`), pakai konfigurasi pribadi tsb.
    """
    override = db.info.get("ai_config_override")
    if isinstance(override, dict):
        return override

    if is_unified_configured(db):
        preset = (_get_unified_raw(db, "preset") or "CUSTOM").upper()
        if preset not in AI_PRESETS:
            preset = "CUSTOM"
        preset_meta = AI_PRESETS[preset]
        base_url = _get_unified_raw(db, "base_url") or preset_meta["base_url"]
        api_key = _get_unified_raw(db, "api_key", encrypted=True)
        model = _get_unified_raw(db, "model") or preset_meta["default_model"]
        vision_model = _get_unified_raw(db, "vision_model")
        return {
            "configured": True,
            "preset": preset,
            "label": preset_meta["label"],
            "base_url": base_url,
            "api_key": api_key,
            "api_key_configured": bool(api_key),
            "api_key_masked": mask_api_key(api_key) if api_key else None,
            "model": model,
            "vision_model": vision_model,
            "requires_api_key": preset_meta["requires_api_key"],
            "extract_chunk_chars": preset_meta["extract_chunk_chars"],
        }

    legacy_key = get_active_provider(db)
    preset = legacy_key if legacy_key in AI_PRESETS else "CUSTOM"
    preset_meta = AI_PRESETS[preset]

    if legacy_key == "GEMINI":
        api_key = get_provider_config(db, "GEMINI", "api_key", encrypted=True) or GEMINI_API_KEY
        model = get_provider_config(db, "GEMINI", "model") or GEMINI_MODEL
        base_url = preset_meta["base_url"]
        vision_model = ""
    else:
        api_key = ""
        base_url = get_provider_base_url(db, "OLLAMA", OLLAMA_BASE_URL)
        model = get_provider_config(db, "OLLAMA", "model") or OLLAMA_MODEL
        vision_model = (
            get_provider_config(db, "OLLAMA", "vision_model") or OLLAMA_VISION_MODEL
        )

    return {
        "configured": False,
        "preset": preset,
        "label": preset_meta["label"],
        "base_url": base_url,
        "api_key": api_key,
        "api_key_configured": bool(api_key),
        "api_key_masked": mask_api_key(api_key) if api_key else None,
        "model": model,
        "vision_model": vision_model,
        "requires_api_key": preset_meta["requires_api_key"],
        "extract_chunk_chars": preset_meta["extract_chunk_chars"],
    }


def save_unified_ai_config(
    db: Session,
    *,
    preset: str,
    base_url: str,
    model: str,
    vision_model: str = "",
    api_key: str | None = None,
    clear_api_key: bool = False,
) -> dict:
    preset_key = (preset or "CUSTOM").strip().upper()
    if preset_key not in AI_PRESETS:
        preset_key = "CUSTOM"

    validated_url = validate_base_url(base_url)
    cleaned_model = (model or "").strip()
    if not cleaned_model:
        raise HTTPException(status_code=400, detail="Nama model AI wajib diisi.")

    _set_unified_raw(db, "preset", preset_key)
    _set_unified_raw(db, "base_url", validated_url)
    _set_unified_raw(db, "model", cleaned_model)

    cleaned_vision = (vision_model or "").strip()
    if cleaned_vision:
        _set_unified_raw(db, "vision_model", cleaned_vision)
    else:
        _delete_unified_raw(db, "vision_model")

    if clear_api_key:
        _delete_unified_raw(db, "api_key")
    elif api_key is not None and api_key.strip():
        _set_unified_raw(db, "api_key", api_key.strip(), encrypt=True)

    _set_unified_raw(db, "configured", "1")
    db.commit()
    return get_unified_ai_config(db)


def validate_user_ai_base_url(url: str, *, allow_local: bool = False) -> str:
    """Validasi URL endpoint AI pribadi dengan perlindungan anti-SSRF di produksi."""
    import ipaddress
    from urllib.parse import urlparse
    import config as app_config

    validated = validate_base_url(url)
    if allow_local or app_config.APP_MODE != "production":
        return validated

    parsed = urlparse(validated)
    if parsed.scheme != "https":
        raise HTTPException(
            status_code=400,
            detail="Di mode produksi, Base URL AI pribadi wajib menggunakan HTTPS.",
        )
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local") or host.endswith(".internal"):
        raise HTTPException(
            status_code=400,
            detail="Base URL AI pribadi tidak boleh mengarah ke alamat lokal/internal.",
        )
    try:
        ip_obj = ipaddress.ip_address(host)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
        ):
            raise HTTPException(
                status_code=400,
                detail="Base URL AI pribadi tidak boleh mengarah ke alamat IP privat/internal.",
            )
    except ValueError:
        pass
    return validated


def get_user_ai_config(db: Session, user_id: int) -> dict | None:
    """Ambil konfigurasi AI pribadi (BYOK) milik user dari `t_user_ai_config`."""
    from models import UserAiConfig

    row = db.query(UserAiConfig).filter(UserAiConfig.user_id == user_id).first()
    if not row:
        return None
    preset = (row.preset or "GEMINI").strip().upper()
    if preset not in AI_PRESETS:
        preset = "CUSTOM"
    preset_meta = AI_PRESETS[preset]
    api_key = ""
    if row.api_key_encrypted:
        try:
            api_key = _decrypt(row.api_key_encrypted, db)
        except Exception:
            api_key = ""
    base_url = (row.base_url or "").strip() or preset_meta["base_url"]
    model = (row.model or "").strip() or preset_meta["default_model"]
    vision_model = (row.vision_model or "").strip()
    is_ready = bool(model) and bool(base_url) and (
        not preset_meta["requires_api_key"] or bool(api_key)
    )
    return {
        "configured": is_ready,
        "source": "USER_BYOK",
        "preset": preset,
        "label": preset_meta["label"],
        "base_url": base_url,
        "api_key": api_key,
        "api_key_configured": bool(api_key),
        "api_key_masked": mask_api_key(api_key) if api_key else None,
        "model": model,
        "vision_model": vision_model,
        "requires_api_key": preset_meta["requires_api_key"],
        "extract_chunk_chars": preset_meta["extract_chunk_chars"],
    }


def save_user_ai_config(
    db: Session,
    user_id: int,
    *,
    preset: str,
    base_url: str,
    model: str,
    vision_model: str = "",
    api_key: str | None = None,
    clear_api_key: bool = False,
    allow_local: bool = False,
) -> dict:
    from models import UserAiConfig

    preset_key = (preset or "GEMINI").strip().upper()
    if preset_key not in AI_PRESETS:
        preset_key = "CUSTOM"
    preset_meta = AI_PRESETS[preset_key]

    effective_url = (base_url or "").strip() or preset_meta["base_url"]
    validated_url = validate_user_ai_base_url(effective_url, allow_local=allow_local)

    cleaned_model = (model or "").strip()
    if not cleaned_model:
        raise HTTPException(status_code=400, detail="Nama model AI wajib diisi.")

    row = db.query(UserAiConfig).filter(UserAiConfig.user_id == user_id).first()
    if not row:
        row = UserAiConfig(user_id=user_id)
        db.add(row)

    row.preset = preset_key
    row.base_url = validated_url
    row.model = cleaned_model
    row.vision_model = (vision_model or "").strip() or None

    if clear_api_key:
        row.api_key_encrypted = None
    elif api_key is not None and api_key.strip():
        row.api_key_encrypted = _encrypt(api_key.strip(), db)

    db.commit()
    return get_user_ai_config(db, user_id) or {}


def delete_user_ai_config(db: Session, user_id: int) -> None:
    from models import UserAiConfig

    db.query(UserAiConfig).filter(UserAiConfig.user_id == user_id).delete()
    db.commit()


async def check_openai_compatible_status(
    base_url: str,
    api_key: str,
    model: str,
    *,
    preset: str = "CUSTOM",
    label: str = "AI Aktif",
    requires_api_key: bool = False,
) -> ProviderStatus:
    endpoint = normalize_openai_base_url(base_url, preset)
    masked = mask_api_key(api_key) if api_key else None

    if not endpoint:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=False,
            model=model or "",
            requires_api_key=requires_api_key,
            masked_key=masked,
            configurable_base_url=True,
            base_url=base_url or "",
            detail="Alamat endpoint (Base URL) AI belum diatur.",
        )

    if requires_api_key and not api_key:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=False,
            model=model or "",
            requires_api_key=True,
            masked_key=None,
            configurable_base_url=True,
            base_url=endpoint,
            detail=f"API key {label} belum diatur.",
        )

    if not model:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=False,
            model="",
            requires_api_key=requires_api_key,
            masked_key=masked,
            configurable_base_url=True,
            base_url=endpoint,
            detail="Nama model AI belum diatur.",
        )

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(f"{endpoint}/models", headers=headers)
            if response.status_code in (401, 403):
                return ProviderStatus(
                    provider=preset,
                    label=label,
                    online=False,
                    configured=False,
                    model=model,
                    requires_api_key=requires_api_key,
                    masked_key=masked,
                    configurable_base_url=True,
                    base_url=endpoint,
                    detail="API key ditolak oleh server AI (401/403).",
                )
            response.raise_for_status()
            response.json()
    except httpx.ConnectError:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=bool(model),
            model=model,
            requires_api_key=requires_api_key,
            masked_key=masked,
            configurable_base_url=True,
            base_url=endpoint,
            detail=f"Tidak dapat terhubung ke server AI ({endpoint}).",
        )
    except httpx.TimeoutException:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=bool(model),
            model=model,
            requires_api_key=requires_api_key,
            masked_key=masked,
            configurable_base_url=True,
            base_url=endpoint,
            detail=f"Server AI lambat merespons ({endpoint}).",
        )
    except Exception as exc:
        return ProviderStatus(
            provider=preset,
            label=label,
            online=False,
            configured=bool(model),
            model=model,
            requires_api_key=requires_api_key,
            masked_key=masked,
            configurable_base_url=True,
            base_url=endpoint,
            detail=f"Gagal memeriksa endpoint AI: {str(exc)[:120]}",
        )

    return ProviderStatus(
        provider=preset,
        label=label,
        online=True,
        configured=True,
        model=model,
        requires_api_key=requires_api_key,
        masked_key=masked,
        configurable_base_url=True,
        base_url=endpoint,
        detail=f"Terhubung ke {label} ({model}).",
    )


async def get_unified_ai_status(db: Session) -> ProviderStatus:
    if not is_unified_configured(db):
        return await get_provider_status(db, get_active_provider(db))

    cfg = get_unified_ai_config(db)
    return await check_openai_compatible_status(
        cfg["base_url"],
        cfg["api_key"],
        cfg["model"],
        preset=cfg["preset"],
        label=cfg["label"],
        requires_api_key=cfg["requires_api_key"],
    )


async def call_openai_compatible(
    prompt: str,
    db: Session,
    *,
    larger_output: bool = False,
    image_bytes: bytes | None = None,
    mime_type: str | None = None,
) -> dict:
    cfg = get_unified_ai_config(db)
    endpoint = normalize_openai_base_url(cfg["base_url"], cfg["preset"])
    model = (cfg["vision_model"] or cfg["model"]) if image_bytes else cfg["model"]

    if not endpoint or not model:
        raise HTTPException(
            status_code=503,
            detail="Konfigurasi AI belum lengkap. Hubungi admin di Pengaturan > AI.",
        )

    if cfg["requires_api_key"] and not cfg["api_key"]:
        raise HTTPException(
            status_code=503,
            detail=f"API key {cfg['label']} belum diatur di Pengaturan > AI.",
        )

    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        user_content: str | list[dict] = [
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type or 'image/png'};base64,{b64}"},
            },
        ]
    else:
        user_content = prompt

    payload: dict = {
        "model": model,
        "messages": [{"role": "user", "content": user_content}],
        "temperature": 0.3,
        "max_tokens": 4096 if larger_output else 2048,
    }
    if not image_bytes:
        payload["response_format"] = {"type": "json_object"}

    headers = {"Content-Type": "application/json"}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"

    timeout = 180.0 if (larger_output or image_bytes) else 120.0
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{endpoint}/chat/completions",
                headers=headers,
                json=payload,
            )
            if response.status_code == 400 and "response_format" in payload:
                payload.pop("response_format", None)
                response = await client.post(
                    f"{endpoint}/chat/completions",
                    headers=headers,
                    json=payload,
                )
            response.raise_for_status()
            data = response.json()
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail=f"Tidak dapat terhubung ke server AI ({endpoint}).",
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="AI terlalu lama memproses permintaan. Coba lagi.",
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise HTTPException(
                status_code=502,
                detail="Server AI menolak API key (401/403). Periksa Pengaturan > AI.",
            )
        raise HTTPException(
            status_code=502,
            detail=f"Server AI mengembalikan error ({exc.response.status_code}): {exc.response.text[:200]}",
        )

    choices = data.get("choices") or []
    content = ""
    if choices and isinstance(choices[0], dict):
        content = (choices[0].get("message") or {}).get("content") or ""

    if not content:
        raise HTTPException(
            status_code=502,
            detail="AI mengembalikan respons kosong.",
        )

    return _parse_ai_json(content, cfg["label"])
