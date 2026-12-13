from datetime import datetime

from pydantic import BaseModel, Field
from roles import Role

# ==========================================
# NOTIFICATION
# ==========================================

class NotificationResponse(BaseModel):

    id: int
    title: str
    message: str | None = None
    link: str | None = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True



# ==========================================
# CREATE USER
# ==========================================

class UserCreate(BaseModel):

    username: str = Field(min_length=3)

    password: str = Field(min_length=6)

    full_name: str | None = None

    role: str = Role.SISWA

    is_active: bool = True

# ==========================================
# USER RESPONSE
# ==========================================

class UserResponse(BaseModel):

    id: int

    username: str

    full_name: str | None = None

    role: str

    is_active: bool

    organization_id: int | None = None

    is_super_admin: bool = False

    org_role: str | None = None

    email: str | None = None

    email_verified_at: datetime | None = None

    must_change_password: bool = False

    leaderboard_opt_out: bool = False

    class Config:
        from_attributes = True


# ==========================================
# LOGIN
# ==========================================

class LoginRequest(BaseModel):

    username: str

    password: str


class LoginResponse(BaseModel):

    success: bool

    message: str

    access_token: str | None = None

    token_type: str | None = None

    refresh_token: str | None = None

    email_verified: bool = True


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    agree_terms: bool = False
    turnstile_token: str | None = None
    join_code: str | None = Field(default=None, max_length=32)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: str | None = Field(default=None, max_length=255)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    turnstile_token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10, max_length=256)
    

# ==========================================
# USER UPDATE
# ==========================================

class UserUpdate(BaseModel):

    username: str

    full_name: str | None = None

    role: str

    is_active: bool = True
    

# ==========================================
# PASSWORD
# ==========================================

class PasswordReset(BaseModel):
    new_password: str = Field(min_length=6)

class ChangePassword(BaseModel):
    current_password: str
    new_password: str


class SubjectCreate(BaseModel):
    code: str
    name: str
    description: str | None = None
    is_active: bool = True


class SubjectUpdate(BaseModel):
    code: str
    name: str
    description: str | None = None
    is_active: bool = True


class SubjectResponse(BaseModel):
    id: int
    code: str
    name: str
    description: str | None = None
    is_active: bool

    class Config:
        from_attributes = True


class QuestionOptionCreate(BaseModel):
    option_code: str
    option_text: str
    is_correct: bool = False


class QuestionOptionResponse(BaseModel):
    id: int
    option_code: str
    option_text: str
    is_correct: bool

    class Config:
        from_attributes = True


class QuestionCreate(BaseModel):
    subject_id: int
    question_code: str | None = Field(default=None, max_length=40)
    stimulus_text: str | None = None
    question_text: str
    image_position: str = "AFTER_STIMULUS"
    question_type: str = "MULTIPLE_CHOICE"
    difficulty: str = "MEDIUM"
    true_label: str | None = "Benar"
    false_label: str | None = "Salah"
    explanation: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    points: float = 1
    is_active: bool = True
    source: str = "MANUAL"
    options: list[QuestionOptionCreate]


class QuestionUpdate(BaseModel):
    subject_id: int
    question_code: str | None = Field(default=None, max_length=40)
    stimulus_text: str | None = None
    question_text: str
    image_position: str = "AFTER_STIMULUS"
    question_type: str = "MULTIPLE_CHOICE"
    difficulty: str = "MEDIUM"
    true_label: str | None = "Benar"
    false_label: str | None = "Salah"
    explanation: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    points: float = 1
    is_active: bool = True
    source: str = "MANUAL"
    options: list[QuestionOptionCreate]


# ==========================================
# GENERATE SOAL DENGAN AI (OLLAMA)
# ==========================================

class AIQuestionGenerateRequest(BaseModel):
    subject_id: int
    question_type: str = "MULTIPLE_CHOICE"
    difficulty: str = "MEDIUM"
    materi: str = Field(min_length=1)
    additional_instruction: str | None = None

    # True kalau guru mencentang "Buat soal bergambar" di form.
    # Menambahkan instruksi & field "image_description" ke prompt
    # AI (lihat build_ai_prompt di routers/questions.py) -- AI
    # HANYA mendeskripsikan gambar yang cocok dalam bentuk teks,
    # TIDAK benar-benar membuat file gambarnya (provider AI yang
    # dipakai project ini adalah model teks, bukan model generate
    # gambar). Guru tetap harus mencari/membuat gambar itu sendiri
    # dan mengunggahnya manual lewat form Tambah/Edit Soal seperti
    # biasa.
    with_image: bool = False

    # Prompt final yang sudah diperiksa/diedit guru di langkah
    # preview. Kalau diisi, dipakai APA ADANYA untuk memanggil
    # Ollama (menggantikan build_ai_prompt otomatis). Kalau
    # kosong/null, backend tetap menyusun prompt otomatis dari
    # materi/difficulty/additional_instruction seperti biasa.
    prompt: str | None = None


class AIPromptPreviewResponse(BaseModel):
    prompt: str


class AIQuestionGenerateResponse(BaseModel):
    subject_id: int
    stimulus_text: str | None = None
    question_text: str
    image_position: str = "AFTER_STIMULUS"
    question_type: str = "MULTIPLE_CHOICE"
    difficulty: str
    explanation: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    points: float = 1
    options: list[QuestionOptionCreate]

    # Diisi HANYA kalau request_data.with_image = True dan AI
    # benar-benar mengembalikan field "image_description" yang
    # tidak kosong. Ini teks saran/deskripsi ilustrasi dari AI --
    # BUKAN gambar sungguhan (lihat catatan with_image di atas).
    # Ditampilkan ke guru sebagai pengingat di form Tambah/Edit
    # Soal supaya tahu gambar seperti apa yang perlu disiapkan &
    # diunggah manual.
    image_description: str | None = None

    # Diisi kalau lapisan verifikasi mandiri (lihat
    # routers/questions.py -> _verify_answer_consistency)
    # mendeteksi bahwa opsi yang ditandai benar TIDAK sejalan
    # dengan pembahasannya sendiri. None kalau konsisten, atau
    # kalau verifikasi gagal dijalankan (mis. provider AI lagi
    # error) — dalam kasus gagal, generate soal TETAP lanjut
    # apa adanya, cuma tanpa jaminan tambahan ini.
    consistency_warning: str | None = None


# ==========================================
# PEMBAHASAN DENGAN AI (tombol di form Tambah/Edit Soal)
#
# Request berisi ISI FORM saat ini (bukan data dari database), supaya
# cocok dengan editan yang belum disimpan. Sengaja longgar di sini
# (option_text boleh kosong) -- validasi dengan pesan yang jelas untuk
# guru dilakukan di routers/questions.py -> _prepare_explanation_input.
# Response hanya DRAF: tidak ada yang disimpan.
# ==========================================
class AIExplanationOption(BaseModel):
    option_code: str
    option_text: str = ""
    # Dikirim frontend & tetap diterima di sini untuk kompatibilitas
    # bentuk data dengan AIVerifyAnswerRequest (yang me-reuse tipe ini
    # dan MEMANG butuh field ini) -- tapi endpoint /ai-explanation
    # sendiri SEKARANG mengabaikannya sepenuhnya (lihat require_answer
    # di _prepare_explanation_input, routers/questions.py): pembahasan
    # dibuat tanpa tahu kunci jawaban, kunci ditandai manual belakangan.
    is_correct: bool = False


class AIExplanationRequest(BaseModel):
    question_text: str
    question_type: str = "MULTIPLE_CHOICE"
    options: list[AIExplanationOption]
    # Opsional: nama mapel dipakai sebagai konteks tambahan di prompt.
    subject_id: int | None = None
    question_id: int | None = None
    detail_level: str = "short"  # "short" atau "detailed"


class AIExplanationResponse(BaseModel):
    explanation: str


# ==========================================
# VERIFIKASI JAWABAN DENGAN AI (tombol TERPISAH & OPSIONAL,
# "Verifikasi Jawaban")
#
# BEDA dari AIExplanationRequest/Response di atas: endpoint ini
# TIDAK memberi tahu AI jawaban mana yang benar -- justru meminta AI
# menyimpulkan sendiri dari nol, untuk mengecek independen apakah
# kunci yang guru tandai di form itu sendiri masuk akal. Reuse
# AIExplanationOption karena bentuk datanya sama persis.
# ==========================================

class AIVerifyAnswerRequest(BaseModel):
    question_text: str
    question_type: str = "MULTIPLE_CHOICE"
    options: list[AIExplanationOption]
    question_id: int | None = None


class AIVerifyAnswerResponse(BaseModel):
    # False kalau verifikasi gagal dijalankan (provider AI error/
    # timeout/JSON tidak valid) -- dalam kasus ini verified_option_code
    # dan matches ikut None, dan message berisi alasannya untuk guru.
    checked: bool
    verified_option_code: str | None = None
    # None kalau checked=False. True/False kalau checked=True --
    # apakah kesimpulan independen AI sama dengan kunci yang ditandai
    # guru di form.
    matches: bool | None = None
    message: str
    # Diisi HANYA saat checked=True dan matches=False -- pembahasan
    # versi AI untuk verified_option_code, dihasilkan DALAM panggilan
    # AI yang sama dengan verifikasi (tidak ada panggilan AI
    # tambahan). None kalau matches=True (tidak dibutuhkan guru) atau
    # checked=False. Frontend menawarkan ini sebagai pengganti isi
    # kolom Pembahasan lewat tombol "Gunakan pembahasan ini" --
    # TIDAK otomatis mencentang ulang opsi jawabannya, guru tetap
    # perlu menandai manual.
    suggested_explanation: str | None = None


# ==========================================
# IMPOR SOAL DARI DOKUMEN (PDF/DOCX/TXT)
#
# BEDA dari AIQuestionGenerateResponse di atas: fitur ini TIDAK
# meminta AI membuat soal baru dari materi, melainkan MEMBACA
# ULANG soal yang SUDAH ADA di dalam dokumen yang diupload guru
# (mis. file bank soal lama), lalu menstrukturkannya ke format
# yang dipakai aplikasi ini — supaya guru tidak perlu mengetik
# ulang manual satu-satu.
# ==========================================

class AIExtractedQuestion(BaseModel):
    question_text: str
    question_type: str = "MULTIPLE_CHOICE"
    difficulty: str = "MEDIUM"
    true_label: str | None = "Benar"
    false_label: str | None = "Salah"
    explanation: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    points: float = 1
    options: list[QuestionOptionCreate]

    # Diisi kalau hasil ekstraksi untuk soal ini punya kejanggalan
    # ringan yang TIDAK sampai membuatnya ditolak (mis. jumlah opsi
    # kurang dari 5 di dokumen aslinya) — guru tetap bisa
    # memeriksa/melengkapi manual sebelum menyimpan, alih-alih soal
    # itu didiamkan hilang begitu saja dari hasil ekstraksi.
    warning: str | None = None


class AIDocumentChunk(BaseModel):
    chunk_text: str

    # Perkiraan jumlah soal yang "dijanjikan" potongan ini (dari
    # jumlah blok penomoran yang terdeteksi saat dokumen dipecah di
    # backend). Dikirim balik oleh frontend saat memanggil
    # /process-chunk untuk potongan yang sama, dipakai backend
    # menghitung skipped_count yang akurat.
    expected_count: int = 0


class AIDocumentPrepareResponse(BaseModel):
    subject_id: int
    subject_name: str

    # Daftar potongan teks yang HARUS diproses frontend satu per
    # satu lewat POST /questions/ai-extract-document/process-chunk
    # (satu potongan = satu panggilan AI). Endpoint yang
    # mengembalikan ini SENGAJA tidak memanggil AI sama sekali,
    # jadi cepat & tidak berisiko timeout.
    chunks: list[AIDocumentChunk]


class AIChunkProcessRequest(BaseModel):
    subject_id: int
    chunk_text: str
    expected_count: int = 0
    question_type: str = "MULTIPLE_CHOICE"


class AIChunkProcessResponse(BaseModel):
    questions: list[AIExtractedQuestion]

    # Jumlah blok soal DI POTONGAN INI yang gagal total di-parse
    # jadi struktur valid dan karena itu tidak ikut muncul di
    # `questions`. Frontend menjumlahkan angka ini dari semua
    # potongan untuk ditampilkan ke guru.
    skipped_count: int = 0


# ==========================================
# MULTI-PROVIDER AI — GENERIK (Ollama, Gemini, dst)
#
# Dipakai halaman Admin Settings & endpoint status AI. Struktur ini
# SENGAJA dibuat generik (list provider, bukan field terpisah per
# nama) supaya menambah provider baru (mis. OpenAI, Claude API,
# DeepSeek) TIDAK perlu mengubah schema ini — cukup daftarkan
# provider barunya di backend/ai_providers.py, provider baru itu
# otomatis muncul di response ini.
# ==========================================

class ProviderStatus(BaseModel):
    provider: str  # ID unik provider, mis. "OLLAMA", "GEMINI"
    label: str
    requires_api_key: bool
    configured: bool
    online: bool
    model: str
    detail: str | None = None
    masked_key: str | None = None  # mis. "••••••••ab12" — tidak pernah key penuh
    # Alamat server (host) provider ini — HANYA relevan untuk provider
    # yang berjalan sebagai server terpisah (mis. Ollama), bukan cloud
    # API dengan endpoint tetap (mis. Gemini). Lihat configurable_base_url.
    configurable_base_url: bool = False
    base_url: str | None = None  # nilai EFEKTIF yang sedang dipakai (override admin, atau default)
    default_base_url: str | None = None  # nilai bawaan dari .env, dipakai kalau admin belum override
    # Model KHUSUS untuk fitur "Impor Soal dari Gambar" (lihat
    # ai_vision.py) -- terpisah dari `model` di atas (yang untuk
    # generate/impor soal dari TEKS). Cuma relevan untuk provider yang
    # base_url-nya bisa diarahkan admin (saat ini: Ollama) -- provider
    # lain (mis. Gemini) pakai `model` yang sama untuk teks maupun
    # gambar, jadi field ini tetap None.
    vision_model: str | None = None


class AIProvidersResponse(BaseModel):
    active_provider: str
    providers: list[ProviderStatus] = Field(default_factory=list)


class AIProviderUpdate(BaseModel):
    provider: str = Field(min_length=1)


class ProviderConfigUpdate(BaseModel):
    # None/tidak dikirim -> field tidak diubah (biarkan nilai lama).
    # String kosong "" -> sengaja dikosongkan/dihapus (base_url kembali
    # ke default .env, api_key/model kembali ke belum diisi).
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    # Sama polanya dengan `model`: None = tidak diubah, "" = hapus
    # override (kembali ke OLLAMA_VISION_MODEL di .env / kosong).
    # Hanya dipakai provider yang mendukungnya (saat ini: Ollama).
    vision_model: str | None = None


class AIStatusResponse(BaseModel):
    active_provider: str
    online: bool
    reason: str | None = None


class AIPresetItem(BaseModel):
    key: str
    label: str
    base_url: str
    requires_api_key: bool
    default_model: str
    default_vision_model: str = ""


class UnifiedAIConfigResponse(BaseModel):
    configured: bool
    preset: str
    label: str
    base_url: str
    requires_api_key: bool
    api_key_configured: bool
    masked_key: str | None = None
    model: str
    vision_model: str = ""
    online: bool
    detail: str | None = None
    presets: list[AIPresetItem] = Field(default_factory=list)


class UnifiedAIConfigUpdate(BaseModel):
    preset: str = "CUSTOM"
    base_url: str = Field(min_length=1)
    model: str = Field(min_length=1)
    vision_model: str = ""
    api_key: str | None = None
    clear_api_key: bool = False


# ==========================================
# SECRET_KEY (Pengaturan > Keamanan)
# ==========================================

class SecretKeyStatusResponse(BaseModel):
    is_configured: bool
    masked_key: str | None = None
    updated_at: datetime | None = None
    changed_by: str | None = None


class SecretKeyUpdateRequest(BaseModel):
    new_secret_key: str = Field(min_length=1)


class SecretKeyActionResponse(BaseModel):
    success: bool
    message: str


class PostgresBackupAvailabilityResponse(BaseModel):
    enabled: bool
    message: str | None = None


class PostgresBackupSettingsRequest(BaseModel):
    subdirectory: str = Field(default="", max_length=200)
    retention_count: int = Field(default=14, ge=1, le=1000)


class PostgresBackupSettingsResponse(BaseModel):
    base_directory: str
    backup_directory: str
    subdirectory: str
    retention_count: int
    verified: bool = False


class PostgresBackupFileResponse(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime
    schema_version: int | None = None


class PostgresBackupListResponse(BaseModel):
    backups: list[PostgresBackupFileResponse] = Field(default_factory=list)
    retention_count: int


class PostgresBackupDeleteResponse(BaseModel):
    success: bool
    message: str


class PostgresRestoreResponse(BaseModel):
    success: bool
    message: str
    safety_backup_filename: str


class PracticeUpsertRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    subject_id: int
    question_ids: list[int] = Field(min_length=1, max_length=200)
    status: str = "DRAFT"
    shuffle_questions: bool = True
    shuffle_options: bool = False


class PracticeManagementResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    subject_id: int
    subject_name: str
    created_by: int
    created_by_name: str
    status: str
    shuffle_questions: bool
    shuffle_options: bool
    question_ids: list[int] = Field(default_factory=list)
    question_count: int
    student_count: int
    attempt_count: int
    created_at: datetime
    updated_at: datetime


class PracticeManagementListResponse(BaseModel):
    practices: list[PracticeManagementResponse] = Field(default_factory=list)


class PracticeAttemptHistoryItem(BaseModel):
    attempt_id: int
    student_name: str
    student_code: str
    school_name: str | None = None
    status: str
    question_count: int
    correct_count: int
    wrong_count: int
    unanswered_count: int
    started_at: datetime
    finished_at: datetime | None = None


class PracticeAttemptHistoryResponse(BaseModel):
    attempts: list[PracticeAttemptHistoryItem] = Field(default_factory=list)
    total: int
    offset: int
    limit: int


class PracticeQuestionPickerOption(BaseModel):
    option_code: str
    option_text: str


class PracticeQuestionPickerItem(BaseModel):
    id: int
    question_text: str
    question_type: str
    difficulty: str | None = None
    kelas: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    is_active: bool
    has_image: bool
    options: list[PracticeQuestionPickerOption] = Field(default_factory=list)


class PracticeQuestionPickerResponse(BaseModel):
    data: list[PracticeQuestionPickerItem] = Field(default_factory=list)
    total: int


class PracticeStudentListItem(BaseModel):
    id: int
    title: str
    description: str | None = None
    subject_id: int
    subject_name: str
    question_count: int
    attempt_count: int
    completed_attempt_count: int
    active_attempt_id: int | None = None
    kelas_list: list[str] = Field(default_factory=list)
    materi_list: list[str] = Field(default_factory=list)


class PracticeStudentListResponse(BaseModel):
    practices: list[PracticeStudentListItem] = Field(default_factory=list)


class PracticeAttemptStartResponse(BaseModel):
    attempt_id: int
    practice_id: int
    title: str
    question_count: int
    status: str


class PracticeAttemptQuestionOption(BaseModel):
    option_code: str
    option_text: str


class PracticeAttemptQuestion(BaseModel):
    id: int
    question_number: int
    stimulus_text: str | None = None
    question_text: str
    image_position: str = "AFTER_STIMULUS"
    question_type: str
    true_label: str | None = None
    false_label: str | None = None
    has_image: bool
    options: list[PracticeAttemptQuestionOption] = Field(default_factory=list)
    selected_option: str | None = None
    is_checked: bool = False
    is_correct: bool | None = None
    correct_option_codes: list[str] | None = None
    correct_answers: list[str] | None = None
    explanation: str | None = None


class PracticeAttemptDetailResponse(BaseModel):
    attempt_id: int
    practice_id: int
    title: str
    description: str | None = None
    status: str
    question_count: int
    current_answers: int
    correct_count: int
    wrong_count: int
    unanswered_count: int
    questions: list[PracticeAttemptQuestion] = Field(default_factory=list)


class PracticeAnswerRequest(BaseModel):
    question_id: int
    selected_option: str = Field(min_length=1, max_length=2000)


class PracticeDraftAnswerRequest(BaseModel):
    question_id: int
    selected_option: str = Field(max_length=2000)


class PracticeAnswerResponse(BaseModel):
    question_id: int
    selected_option: str
    is_correct: bool
    correct_option_codes: list[str] = Field(default_factory=list)
    correct_answers: list[str] = Field(default_factory=list)
    explanation: str | None = None


class PracticeDraftAnswerResponse(BaseModel):
    question_id: int
    selected_option: str
    is_checked: bool = False


class PracticeAttemptFinishResponse(BaseModel):
    attempt_id: int
    status: str
    question_count: int
    correct_count: int
    wrong_count: int
    unanswered_count: int
    message: str


class QuestionResponse(BaseModel):
    id: int
    subject_id: int
    question_code: str | None = None
    source_question_id: int | None = None
    stimulus_text: str | None = None
    question_text: str
    image_position: str = "AFTER_STIMULUS"
    question_type: str
    difficulty: str
    true_label: str | None = "Benar"
    false_label: str | None = "Salah"
    explanation: str | None = None
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    points: float
    is_active: bool
    source: str = "MANUAL"
    created_by: int | None = None
    has_image: bool = False
    options: list[QuestionOptionResponse] = Field(
        default_factory=list
    )

    class Config:
        from_attributes = True


class QuestionListResponse(BaseModel):
    data: list[QuestionResponse]
    total: int


# ==========================================
# TRYOUT
# ==========================================


class TryoutQuestionCreate(BaseModel):

    question_id: int

    question_number: int

    points: float = 1


class TryoutCreate(BaseModel):

    title: str

    description: str | None = None

    subject_id: int

    grade: str | None = None

    duration_minutes: int = 60

    max_score: float = 100

    weight_pg: float = 40
    weight_mcma: float = 35
    weight_bs: float = 25

    difficulty: str | None = None

    is_active: bool = True

    start_at: datetime | None = None
    end_at: datetime | None = None
    access_code: str | None = None

    questions: list[TryoutQuestionCreate] = []


class TryoutUpdate(BaseModel):

    title: str

    description: str | None = None

    subject_id: int

    grade: str | None = None

    duration_minutes: int = 60

    max_score: float = 100

    weight_pg: float = 40
    weight_mcma: float = 35
    weight_bs: float = 25

    difficulty: str | None = None

    is_active: bool = True

    start_at: datetime | None = None
    end_at: datetime | None = None
    access_code: str | None = None

    questions: list[TryoutQuestionCreate] = []


class TryoutStartRequest(BaseModel):
    access_code: str | None = None


class TryoutQuestionResponse(BaseModel):

    id: int

    question_id: int

    question_number: int

    points: float

    class Config:
        from_attributes = True


class TryoutResponse(BaseModel):

    id: int

    title: str

    description: str | None = None

    subject_id: int

    grade: str | None = None

    duration_minutes: int

    total_questions: int

    max_score: float

    weight_pg: float = 40
    weight_mcma: float = 35
    weight_bs: float = 25

    difficulty: str | None = None

    created_by: int

    is_active: bool

    questions: list[TryoutQuestionResponse] = Field(
        default_factory=list
    )

    class Config:
        from_attributes = True
# ==========================================
# STUDENT (t_student)
# ==========================================

class StudentCreate(BaseModel):

    user_id: int

    student_code: str = Field(min_length=1, max_length=50)

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None

    grade: str | None = None

    class_name: str | None = None


class StudentUpdate(BaseModel):

    student_code: str = Field(min_length=1, max_length=50)

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None

    grade: str | None = None

    class_name: str | None = None


# ==========================================
# TEACHER (t_teacher)
# ==========================================

class TeacherCreate(BaseModel):

    user_id: int

    teacher_code: str = Field(min_length=1, max_length=50)

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None


class TeacherUpdate(BaseModel):

    teacher_code: str = Field(min_length=1, max_length=50)

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None


# ==========================================
# STUDENT SELF-SERVICE PROFILE (t_student)
# ==========================================

class StudentProfileUpdate(BaseModel):

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None

    grade: str | None = None

    class_name: str | None = None


# ==========================================
# TEACHER SELF-SERVICE PROFILE (t_teacher)
# ==========================================

class TeacherProfileUpdate(BaseModel):

    full_name: str = Field(min_length=1, max_length=150)

    school_name: str | None = None


# ==========================================
# ACCOUNT SELF-SERVICE PROFILE (t_user)
#
# Untuk update nama tampilan akun sendiri
# (dipakai semua role, mis. halaman Pengaturan).
# ==========================================

class MyProfileUpdate(BaseModel):

    full_name: str = Field(min_length=1, max_length=150)
    email: str | None = Field(default=None, max_length=255)


# ==========================================
# JARINGAN LOKAL (Pengaturan > Jaringan)
#
# Dipakai untuk menampilkan IP address laptop admin di jaringan
# WiFi/LAN yang sedang aktif, supaya laptop/HP lain di jaringan
# yang sama bisa mengakses aplikasi tanpa admin perlu mencari
# tahu IP-nya manual lewat Command Prompt (ipconfig).
# ==========================================

class NetworkAddress(BaseModel):

    interface: str

    ip: str

    frontend_url: str

    backend_url: str


class NetworkInfoResponse(BaseModel):

    hostname: str

    frontend_port: int

    backend_port: int

    addresses: list[NetworkAddress]

    backend_online: bool = True

    # "development" (dijalankan lewat run.py, localhost saja) atau
    # "server" (dijalankan lewat run_server.py, terbuka ke WiFi/LAN).
    mode: str = "development"


# ==========================================
# LEADERBOARD
# ==========================================

class LeaderboardEntryResponse(BaseModel):
    rank: int
    student_id: int
    user_id: int
    student_name: str
    started_at: datetime
    finished_at: datetime
    duration_seconds: int
    score: float
    attempt_number: int = 1
    attempt_total: int = 1


# ==========================================
# ITEM ANALYSIS
# ==========================================

class ItemAnalysisOptionCount(BaseModel):
    option_code: str
    option_text: str = ""
    is_correct: bool = False
    count: int

class ItemAnalysisQuestionStats(BaseModel):
    question_number: int
    question_id: int
    question_text: str
    total_answered: int
    correct_count: int
    wrong_count: int
    blank_count: int
    difficulty_index: float
    options_distribution: list[ItemAnalysisOptionCount]

class ItemAnalysisResponse(BaseModel):
    tryout_id: int
    tryout_title: str
    total_attempts: int
    questions: list[ItemAnalysisQuestionStats]
    
    class Config:
        from_attributes = True

class LeaderboardResponse(BaseModel):
    tryout_id: int
    leaderboard: list[LeaderboardEntryResponse] = Field(default_factory=list)

# ==========================================
# WEAKNESS ANALYSIS
# ==========================================

class SubjectWeaknessAnalysis(BaseModel):
    subject_id: int
    subject_name: str
    total_answered: int
    correct_count: int
    wrong_count: int
    blank_count: int
    accuracy_percentage: float


class RecommendedPracticeItem(BaseModel):
    practice_id: int
    title: str
    subject_name: str


class TopicWeaknessAnalysis(BaseModel):
    subject_id: int
    subject_name: str
    materi: str
    sub_materi: str | None = None
    total_answered: int
    correct_count: int
    wrong_count: int
    blank_count: int
    accuracy_percentage: float
    recommended_practices: list[RecommendedPracticeItem] = Field(default_factory=list)


# ==========================================
# DATABASE SCHEMA VERSION & UPDATE
# ==========================================

class PendingMigrationItem(BaseModel):
    version: int
    description: str


class DbSchemaStatusResponse(BaseModel):
    app_version: str
    current_version: int
    target_version: int
    needs_update: bool
    pending_migrations: list[PendingMigrationItem] = Field(default_factory=list)
    db_host: str | None = None
    db_port: int | None = None
    db_name: str | None = None
    db_engine_version: str | None = None
    app_mode: str | None = None


class DbSchemaUpdateResponse(BaseModel):
    updated_from: int
    current_version: int
    target_version: int
    applied_versions: list[int] = Field(default_factory=list)
    message: str


class AutoTagQuestionResponse(BaseModel):
    question_id: int
    materi: str | None = None
    sub_materi: str | None = None
    fase: str | None = None
    kelas: str | None = None
    difficulty: str | None = None


class AutoTagBatchRequest(BaseModel):
    limit: int = Field(default=15, ge=1, le=25)
    only_mine: bool = False
    subject_id: int | None = None


class AutoTagBatchResponse(BaseModel):
    processed_count: int
    remaining_count: int
    items: list[AutoTagQuestionResponse] = Field(default_factory=list)
    message: str


class DifficultyCalibrationItem(BaseModel):
    question_id: int
    question_text: str
    subject_name: str
    kelas: str | None = None
    current_difficulty: str
    suggested_difficulty: str
    total_answered: int
    correct_count: int
    accuracy_percentage: float


class DifficultyCalibrationResponse(BaseModel):
    min_answers: int
    items: list[DifficultyCalibrationItem] = Field(default_factory=list)


class DifficultyCalibrationApplyItem(BaseModel):
    question_id: int
    difficulty: str


class DifficultyCalibrationApplyRequest(BaseModel):
    items: list[DifficultyCalibrationApplyItem] = Field(default_factory=list)


class DifficultyCalibrationApplyResponse(BaseModel):
    updated_count: int
    message: str


class DifficultyReclassifyBatchRequest(BaseModel):
    limit: int = Field(default=15, ge=1, le=25)
    after_id: int = Field(default=0, ge=0)
    subject_id: int | None = None
    current_difficulty: str | None = None
    skip_calibrated_min_answers: int = Field(default=20, ge=0, le=500)


class DifficultyReclassifyItem(BaseModel):
    question_id: int
    old_difficulty: str
    new_difficulty: str


class DifficultyReclassifyBatchResponse(BaseModel):
    processed_count: int
    changed_count: int
    remaining_count: int
    next_after_id: int
    items: list[DifficultyReclassifyItem] = Field(default_factory=list)
    message: str


class TopicCoverageItem(BaseModel):
    materi: str
    sub_materi: str
    fase: str | None = None
    kelas: str | None = None
    in_catalog: bool = True
    total_questions: int = 0
    easy_count: int = 0
    medium_count: int = 0
    hard_count: int = 0


class QuestionCoverageResponse(BaseModel):
    subject_id: int
    subject_name: str
    has_catalog: bool
    total_questions: int
    unclassified_count: int
    catalog_total_topics: int
    catalog_covered_topics: int
    catalog_missing_topics: int
    catalog_items: list[TopicCoverageItem] = Field(default_factory=list)
    other_items: list[TopicCoverageItem] = Field(default_factory=list)
