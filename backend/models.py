from datetime import datetime

from database import Base, utc_now
from roles import Role
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship


# =========================================================
# ORGANIZATION (MULTI-TENANT)
# =========================================================

class Organization(Base):
    __tablename__ = "t_organization"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    org_type = Column(String(20), nullable=False, default="SCHOOL")
    join_code = Column(String(32), unique=True, nullable=True, index=True)
    join_policy = Column(
        String(20),
        nullable=False,
        default="APPROVAL",
        server_default=text("'APPROVAL'"),
    )
    allow_public_content = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    allow_content_sharing = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    ai_daily_limit = Column(Integer, nullable=True)
    plan = Column(String(30), nullable=False, default="FREE")
    is_active = Column(Boolean, nullable=False, default=True)
    created_by = Column(
        Integer,
        ForeignKey("t_user.id", ondelete="SET NULL", use_alter=True, name="fk_org_created_by"),
        nullable=True,
    )
    created_at = Column(DateTime, nullable=False, default=utc_now)


class JoinRequest(Base):
    __tablename__ = "t_join_request"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
    )
    requested_role = Column(String(20), nullable=False, default="SISWA")
    status = Column(String(20), nullable=False, default="PENDING")
    note = Column(Text, nullable=True)
    reviewed_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        Index(
            "uq_join_request_pending_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("idx_join_request_org_status", "organization_id", "status"),
    )


class OrgApplication(Base):
    __tablename__ = "t_org_application"

    id = Column(Integer, primary_key=True, index=True)
    applicant_user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False)
    org_name = Column(String(150), nullable=False)
    org_type = Column(String(20), nullable=False, default="SCHOOL")
    desired_slug = Column(String(80), nullable=True)
    city = Column(String(100), nullable=True)
    whatsapp = Column(String(30), nullable=True)
    estimated_members = Column(Integer, nullable=True)
    note = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="PENDING")
    reviewed_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    reject_reason = Column(Text, nullable=True)
    created_org_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        Index(
            "uq_org_application_pending_user",
            "applicant_user_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("idx_org_application_status", "status"),
    )


class OrgInvite(Base):
    __tablename__ = "t_org_invite"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    role = Column(String(20), nullable=False, default="SISWA")
    invited_email = Column(String(255), nullable=True)
    max_uses = Column(Integer, nullable=False, default=1)
    used_count = Column(Integer, nullable=False, default=0)
    expires_at = Column(DateTime, nullable=False)
    created_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


# =========================================================
# USER
# =========================================================

class User(Base):
    __tablename__ = "t_user"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=True)

    role = Column(
        String,
        nullable=False,
        default=Role.SISWA
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )

    # =========================================================
    # SESI LOGIN AKTIF (single-session enforcement)
    #
    # Dipakai supaya 1 akun cuma bisa dipakai login di SATU
    # tempat pada satu waktu — mencegah joki/berbagi akun saat
    # tryout. Diisi ulang tiap kali login berhasil (lihat
    # routers/auth.py: login()), dan dicocokkan ke klaim "sid"
    # di dalam JWT pada SETIAP request (lihat dependencies.py:
    # get_current_user()) — bukan cuma dipercaya dari isi token,
    # supaya sesi lama benar-benar bisa "dicabut" sebelum token-
    # nya sendiri kedaluwarsa (mis. lewat tombol Logout, atau
    # tombol 'Paksa Logout' oleh ADMIN).
    #
    # active_session_expires_at SENGAJA disimpan terpisah dari
    # masa berlaku token JWT-nya sendiri: dipakai login() untuk
    # tahu apakah sesi yang tercatat di sini masih "hidup" atau
    # sudah kedaluwarsa dengan sendirinya (sehingga login baru
    # boleh lewat tanpa perlu menunggu ADMIN memaksa logout).
    # =========================================================

    active_session_id = Column(
        String,
        nullable=True
    )

    active_session_expires_at = Column(
        DateTime,
        nullable=True
    )

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    is_super_admin = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    email = Column(
        String(255),
        nullable=True,
    )

    auth_provider = Column(
        String(30),
        nullable=False,
        default="LOCAL",
        server_default=text("'LOCAL'"),
    )

    external_subject = Column(
        String(255),
        nullable=True,
    )

    org_role = Column(
        String(30),
        nullable=True,
    )

    email_verified_at = Column(
        DateTime,
        nullable=True,
    )

    token_version = Column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )

    must_change_password = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    leaderboard_opt_out = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        Index(
            "uq_user_email_lower",
            text("LOWER(email)"),
            unique=True,
            postgresql_where=text("email IS NOT NULL"),
        ),
    )


# =========================================================
# EMAIL VERIFICATION, OUTBOX, & REFRESH TOKENS (TAHAP 3)
# =========================================================


class EmailVerificationToken(Base):
    __tablename__ = "t_email_verification_token"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    purpose = Column(String(30), nullable=False, default="VERIFY_EMAIL")
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class EmailOutbox(Base):
    __tablename__ = "t_email_outbox"

    id = Column(Integer, primary_key=True, index=True)
    to_email = Column(String(255), nullable=False, index=True)
    template = Column(String(60), nullable=False)
    payload = Column(JSONB, nullable=True)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    sent_at = Column(DateTime, nullable=True)


class RefreshToken(Base):
    __tablename__ = "t_refresh_token"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    device = Column(String(120), nullable=True)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


# =========================================================
# KELAS & PENUGASAN TRYOUT (TAHAP 5)
# =========================================================


class OrgClass(Base):
    __tablename__ = "t_class"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(100), nullable=False)
    academic_year = Column(String(30), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class ClassMember(Base):
    __tablename__ = "t_class_member"

    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("t_class.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("class_id", "user_id", name="uq_class_member"),
    )


class ClassTeacher(Base):
    __tablename__ = "t_class_teacher"

    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("t_class.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("class_id", "user_id", name="uq_class_teacher"),
    )


class TryoutAssignment(Base):
    __tablename__ = "t_tryout_assignment"

    id = Column(Integer, primary_key=True, index=True)
    tryout_id = Column(Integer, ForeignKey("t_tryout.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = Column(Integer, ForeignKey("t_class.id", ondelete="CASCADE"), nullable=False, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    start_at = Column(DateTime, nullable=True)
    end_at = Column(DateTime, nullable=True)
    max_attempts = Column(Integer, nullable=True)
    created_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("tryout_id", "class_id", name="uq_tryout_class_assignment"),
    )


# =========================================================
# BERBAGI KONTEN & MODERASI PUBLIC (TAHAP 6)
# =========================================================


class ContentShareRequest(Base):
    __tablename__ = "t_content_share_request"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content_type = Column(String(20), nullable=False)
    content_id = Column(Integer, nullable=False)
    requested_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    note = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    reviewed_by = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    reject_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        Index("idx_share_req_type_status", "content_type", "status"),
    )


class AiUsageLog(Base):
    __tablename__ = "t_ai_usage_log"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(Integer, ForeignKey("t_user.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(50), nullable=False, default="GENERATE")
    usage_date = Column(Date, nullable=False, index=True)
    count = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        Index("idx_ai_usage_org_date", "organization_id", "usage_date"),
    )


class UserAiConfig(Base):
    __tablename__ = "t_user_ai_config"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("t_user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    preset = Column(String(30), nullable=False, default="GEMINI")
    base_url = Column(String(500), nullable=True)
    model = Column(String(200), nullable=True)
    vision_model = Column(String(200), nullable=True)
    api_key_encrypted = Column(Text, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


# =========================================================
# STUDENT
# =========================================================

class Student(Base):
    __tablename__ = "t_student"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("t_user.id"),
        unique=True,
        nullable=False
    )

    student_code = Column(
        String(50),
        unique=True,
        nullable=False
    )

    full_name = Column(
        String(150),
        nullable=False
    )

    school_name = Column(
        String(200),
        nullable=True
    )

    grade = Column(
        String(20),
        nullable=True
    )

    class_name = Column(
        String(50),
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )


# =========================================================
# TEACHER
# =========================================================

class Teacher(Base):
    __tablename__ = "t_teacher"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("t_user.id"),
        unique=True,
        nullable=False
    )

    teacher_code = Column(
        String(50),
        unique=True,
        nullable=False
    )

    full_name = Column(
        String(150),
        nullable=False
    )

    school_name = Column(
        String(200),
        nullable=True
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )


# =========================================================
# SUBJECT
# =========================================================

class Subject(Base):
    __tablename__ = "t_subject"

    id = Column(Integer, primary_key=True, index=True)

    code = Column(
        String(50),
        unique=True,
        nullable=False
    )

    name = Column(
        String(100),
        nullable=False
    )

    description = Column(
        String(500),
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )


# =========================================================
# QUESTION
# =========================================================

class Question(Base):
    __tablename__ = "t_question"

    id = Column(Integer, primary_key=True, index=True)

    subject_id = Column(
        Integer,
        ForeignKey("t_subject.id"),
        nullable=False,
        index=True
    )

    stimulus_text = Column(
        Text,
        nullable=True
    )

    question_text = Column(
        Text,
        nullable=False
    )

    image_position = Column(
        String(30),
        nullable=False,
        default="AFTER_STIMULUS"
    )

    question_type = Column(
        String(30),
        nullable=False,
        default="MULTIPLE_CHOICE",
        index=True
    )

    difficulty = Column(
        String(20),
        nullable=False,
        default="MEDIUM",
        index=True
    )

    true_label = Column(
        String(50),
        nullable=False,
        default="Benar"
    )

    false_label = Column(
        String(50),
        nullable=False,
        default="Salah"
    )

    # Ada di database versi terbaru
    correct_answer = Column(
        String(50),
        nullable=True
    )

    explanation = Column(
        Text,
        nullable=True
    )

    materi = Column(
        String(150),
        nullable=True,
        index=True
    )

    sub_materi = Column(
        String(150),
        nullable=True,
        index=True
    )

    fase = Column(
        String(20),
        nullable=True,
        index=True
    )

    kelas = Column(
        String(30),
        nullable=True,
        index=True
    )

    points = Column(
        Float,
        default=1
    )

    is_active = Column(
        Boolean,
        default=True,
        index=True
    )

    source = Column(
        String(30),
        nullable=False,
        default="MANUAL",
        index=True
    )

    created_by = Column(
        Integer,
        ForeignKey("t_user.id"),
        nullable=True,
        index=True
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )

    # =====================================================
    # GAMBAR SOAL (opsional) — HANYA di pertanyaan, TIDAK di
    # opsi jawaban (keputusan sengaja, per diskusi fitur ini).
    #
    # image_data: bytes mentah gambar, SUDAH dikonversi ke WebP
    # & di-resize server-side sebelum sampai sini (lihat
    # image_service.py) — bukan file asli upload guru apa
    # adanya. LargeBinary dipetakan SQLAlchemy ke BYTEA di
    # PostgreSQL dan otomatis dikonversi ke/dari `bytes` Python.
    #
    # image_mime_type: praktis selalu "image/webp" (karena semua
    # upload dikonversi paksa ke WebP di image_service.py), tapi
    # tetap disimpan eksplisit alih-alih di-hardcode di banyak
    # tempat, jaga-jaga kalau format lain perlu didukung nanti.
    #
    # Keduanya nullable=True -- mayoritas soal tidak pakai
    # gambar sama sekali.
    # =====================================================
    image_data = Column(
        LargeBinary,
        nullable=True
    )

    image_mime_type = Column(
        String(50),
        nullable=True
    )

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    visibility = Column(
        String(20),
        nullable=False,
        default="ORG",
        server_default=text("'ORG'"),
    )

    source_question_id = Column(
        Integer,
        ForeignKey("t_question.id", ondelete="SET NULL"),
        nullable=True,
    )

    question_code = Column(
        String(40),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        Index(
            "uq_question_org_code_lower",
            "organization_id",
            text("LOWER(question_code)"),
            unique=True,
            postgresql_where=text("question_code IS NOT NULL AND organization_id IS NOT NULL"),
        ),
    )

    @property
    def has_image(self) -> bool:
        """Dipakai QuestionResponse (lihat schemas.py) -- list/detail
        soal biasa cuma perlu tahu ADA/TIDAKNYA gambar, bukan ikut
        membawa bytes gambar (berat kalau dikalikan puluhan soal
        sekaligus). Bytes-nya sendiri baru diambil lewat endpoint
        terpisah GET /api/questions/{id}/image, dipanggil browser
        langsung lewat <img src="...">."""
        if "_has_image" in self.__dict__:
            return self.__dict__["_has_image"]
        return self.image_data is not None

    options = relationship(
        "QuestionOption",
        cascade="all, delete-orphan",
        order_by="QuestionOption.option_code"
    )


# =========================================================
# QUESTION OPTION
# =========================================================

class QuestionOption(Base):
    __tablename__ = "t_question_option"

    id = Column(Integer, primary_key=True, index=True)

    question_id = Column(
        Integer,
        ForeignKey("t_question.id"),
        nullable=False,
        index=True
    )

    option_code = Column(
        String(5),
        nullable=False
    )

    option_text = Column(
        Text,
        nullable=False
    )

    is_correct = Column(
        Boolean,
        default=False
    )

    __table_args__ = (
        UniqueConstraint(
            "question_id",
            "option_code",
            name="uq_question_option"
        ),
    )


# =========================================================
# TRYOUT
# =========================================================

class Tryout(Base):
    __tablename__ = "t_tryout"

    id = Column(Integer, primary_key=True, index=True)

    title = Column(
        String(200),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    subject_id = Column(
        Integer,
        ForeignKey("t_subject.id"),
        nullable=False
    )

    grade = Column(
        String(20),
        nullable=True
    )

    duration_minutes = Column(
        Integer,
        nullable=False
    )

    total_questions = Column(
        Integer,
        default=0
    )

    max_score = Column(
        Float,
        default=100
    )

    weight_pg = Column(
        Float,
        default=40
    )

    weight_mcma = Column(
        Float,
        default=35
    )

    weight_bs = Column(
        Float,
        default=25
    )

    # Awalnya field ini untuk tingkat kesulitan (EASY/MEDIUM/HARD),
    # sekarang dipakai sebagai "Keterangan" bebas untuk paket tryout
    # (mis. "Kelas Unggulan", "Paket A"). Nama kolom & atribut TIDAK
    # diganti supaya tidak perlu migrasi DB — cukup nilai yang
    # disimpan berubah jadi teks bebas. Panjang dinaikkan dari 20
    # jadi 150 karakter (batas 150 ditegakkan di validasi
    # aplikasi, lihat routers/tryouts.py).
    difficulty = Column(
        String(150),
        nullable=True
    )

    created_by = Column(
        Integer,
        ForeignKey("t_user.id"),
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True
    )

    start_at = Column(
        DateTime,
        nullable=True
    )

    end_at = Column(
        DateTime,
        nullable=True
    )

    access_code = Column(
        String(32),
        nullable=True
    )

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    visibility = Column(
        String(20),
        nullable=False,
        default="ORG",
        server_default=text("'ORG'"),
    )

    source_tryout_id = Column(
        Integer,
        ForeignKey("t_tryout.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at = Column(DateTime, default=utc_now)


# =========================================================
# TRYOUT QUESTION
# =========================================================

class TryoutQuestion(Base):
    __tablename__ = "t_tryout_question"

    id = Column(Integer, primary_key=True, index=True)

    tryout_id = Column(
        Integer,
        ForeignKey("t_tryout.id"),
        nullable=False
    )

    question_id = Column(
        Integer,
        ForeignKey("t_question.id"),
        nullable=False,
        index=True
    )

    question_number = Column(
        Integer,
        nullable=False
    )

    points = Column(
        Float,
        default=1
    )

    __table_args__ = (
        UniqueConstraint(
            "tryout_id",
            "question_id",
            name="uq_tryout_question"
        ),

        UniqueConstraint(
            "tryout_id",
            "question_number",
            name="uq_tryout_question_number"
        ),
    )


# =========================================================
# PRACTICE (LATIHAN NON-RESMI)
# =========================================================

class Practice(Base):
    __tablename__ = "t_practice"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    subject_id = Column(Integer, ForeignKey("t_subject.id"), nullable=False)
    created_by = Column(Integer, ForeignKey("t_user.id"), nullable=False)
    status = Column(String(20), nullable=False, default="DRAFT")
    shuffle_questions = Column(Boolean, nullable=False, default=True)
    shuffle_options = Column(Boolean, nullable=False, default=False)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    visibility = Column(
        String(20),
        nullable=False,
        default="ORG",
        server_default=text("'ORG'"),
    )
    source_practice_id = Column(
        Integer,
        ForeignKey("t_practice.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        Index("idx_practice_status_subject", "status", "subject_id"),
        Index("idx_practice_created_by", "created_by"),
    )


class PracticeQuestion(Base):
    __tablename__ = "t_practice_question"

    id = Column(Integer, primary_key=True, index=True)
    practice_id = Column(
        Integer,
        ForeignKey("t_practice.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_id = Column(
        Integer,
        ForeignKey("t_question.id", ondelete="RESTRICT"),
        nullable=False,
    )
    question_number = Column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("practice_id", "question_id", name="uq_practice_question"),
        UniqueConstraint(
            "practice_id",
            "question_number",
            name="uq_practice_question_number",
        ),
        Index("idx_practice_question_question_id", "question_id"),
    )


class PracticeAttempt(Base):
    __tablename__ = "t_practice_attempt"

    id = Column(Integer, primary_key=True, index=True)
    practice_id = Column(
        Integer,
        ForeignKey("t_practice.id", ondelete="RESTRICT"),
        nullable=False,
    )
    student_id = Column(Integer, ForeignKey("t_student.id"), nullable=False)
    status = Column(String(20), nullable=False, default="IN_PROGRESS")
    question_order = Column(Text, nullable=False)
    option_order = Column(Text, nullable=False)
    correct_count = Column(Integer, nullable=False, default=0)
    wrong_count = Column(Integer, nullable=False, default=0)
    unanswered_count = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=False, default=utc_now)
    finished_at = Column(DateTime, nullable=True)
    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        Index(
            "uq_practice_attempt_active_student",
            "practice_id",
            "student_id",
            unique=True,
            postgresql_where=text("status = 'IN_PROGRESS'"),
        ),
        Index("idx_practice_attempt_practice", "practice_id"),
        Index("idx_practice_attempt_student", "student_id"),
    )


class PracticeAnswer(Base):
    __tablename__ = "t_practice_answer"

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(
        Integer,
        ForeignKey("t_practice_attempt.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_id = Column(
        Integer,
        ForeignKey("t_question.id", ondelete="RESTRICT"),
        nullable=False,
    )
    selected_option = Column(Text, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    is_checked = Column(Boolean, nullable=False, default=True)
    answered_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_practice_answer"),
        Index("idx_practice_answer_attempt", "attempt_id"),
    )


# =========================================================
# ATTEMPT
# =========================================================

class Attempt(Base):
    __tablename__ = "t_attempt"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("t_student.id"),
        nullable=False
    )

    tryout_id = Column(
        Integer,
        ForeignKey("t_tryout.id"),
        nullable=False
    )

    started_at = Column(
        DateTime,
        nullable=False
    )

    finished_at = Column(
        DateTime,
        nullable=True
    )

    status = Column(
        String(20),
        default="IN_PROGRESS"
    )

    score = Column(
        Float,
        nullable=True
    )

    correct_count = Column(
        Integer,
        default=0
    )

    wrong_count = Column(
        Integer,
        default=0
    )

    unanswered_count = Column(
        Integer,
        default=0
    )

    tab_switches_count = Column(
        Integer,
        default=0,
        nullable=False
    )

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )

    # =====================================================
    # CEGAH RACE CONDITION: DUA ATTEMPT AKTIF BERSAMAAN
    #
    # Endpoint start_tryout() (routers/student.py) sebelumnya
    # hanya CEK dulu ("apakah sudah ada attempt IN_PROGRESS?")
    # baru INSERT kalau tidak ada — pola check-then-act ini
    # tidak aman kalau dua request datang nyaris bersamaan
    # (double-klik tombol mulai, atau dua tab dibuka
    # bersamaan): keduanya bisa lolos pengecekan sebelum
    # salah satu sempat commit, menghasilkan DUA baris
    # IN_PROGRESS untuk siswa+tryout yang sama dan
    # mengacaukan nilai/riwayat (attempt mana yang "asli").
    #
    # Index unik PARSIAL di bawah ini menegakkan di level
    # database: untuk kombinasi (student_id, tryout_id) yang
    # sama, HANYA BOLEH ADA SATU baris dengan
    # status='IN_PROGRESS' pada satu waktu. Sengaja dibuat
    # parsial (pakai *_where, bukan UniqueConstraint biasa)
    # supaya siswa tetap boleh mengerjakan ulang (retake)
    # tryout yang sama berkali-kali — banyak baris dengan
    # status='SUBMITTED' untuk pasangan yang sama tetap sah,
    # yang dilarang cuma dua IN_PROGRESS sekaligus.
    #
    # Kalau dua request tetap lolos race di level aplikasi,
    # PostgreSQL akan menolak INSERT kedua dengan
    # IntegrityError — start_tryout() menangkap ini dan
    # mengambil ulang baris yang menang, bukan menampilkan
    # error 500 ke siswa.
    #
    # PENTING — MIGRASI DATABASE YANG SUDAH ADA:
    # Base.metadata.create_all() TIDAK menambahkan index baru
    # ke tabel yang sudah ada sebelumnya (hanya membuat tabel
    # yang belum ada). Untuk database project_tz.db yang sudah
    # berjalan, index ini perlu dibuat manual sekali lewat SQL:
    #   CREATE UNIQUE INDEX uq_attempt_active_per_student_tryout
    #   ON t_attempt (student_id, tryout_id)
    #   WHERE status = 'IN_PROGRESS';
    # Instalasi baru (database baru) otomatis mendapat index
    # ini lewat create_all() seperti biasa.
    # =====================================================

    __table_args__ = (
        Index(
            "uq_attempt_active_per_student_tryout",
            "student_id",
            "tryout_id",
            unique=True,
            postgresql_where=text("status = 'IN_PROGRESS'"),
        ),
    )


# =========================================================
# ANSWER
# =========================================================

class Answer(Base):
    __tablename__ = "t_answer"

    id = Column(Integer, primary_key=True, index=True)

    attempt_id = Column(
        Integer,
        ForeignKey("t_attempt.id"),
        nullable=False
    )

    question_id = Column(
        Integer,
        ForeignKey("t_question.id"),
        nullable=False,
        index=True
    )

    selected_option = Column(
        String(50),
        nullable=True
    )

    is_correct = Column(
        Boolean,
        nullable=True
    )

    points_earned = Column(
        Float,
        nullable=True
    )

    answered_at = Column(
        DateTime,
        nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "attempt_id",
            "question_id",
            name="uq_attempt_question_answer"
        ),
    )


# =========================================================
# RESULT
# =========================================================

class Result(Base):
    __tablename__ = "t_result"

    id = Column(Integer, primary_key=True, index=True)

    attempt_id = Column(
        Integer,
        ForeignKey("t_attempt.id"),
        unique=True,
        nullable=False
    )

    total_questions = Column(
        Integer,
        nullable=False
    )

    correct_count = Column(
        Integer,
        default=0
    )

    wrong_count = Column(
        Integer,
        default=0
    )

    unanswered_count = Column(
        Integer,
        default=0
    )

    score = Column(
        Float,
        default=0
    )

    percentage = Column(
        Float,
        default=0
    )

    passed = Column(
        Boolean,
        default=False
    )

    completed_at = Column(
        DateTime,
        nullable=True
    )


# =========================================================
# NOTIFICATION
#
# Tabel notifikasi generik lintas role (admin/guru/siswa). Dipicu
# server-side dari finalize_attempt() di routers/student.py setiap
# ada siswa menyelesaikan tryout -- bukan dari halaman frontend
# manapun, jadi tidak perlu mengubah kode di frontend/src/pages/.
# =========================================================

class Notification(Base):
    __tablename__ = "t_notification"

    id = Column(Integer, primary_key=True, index=True)

    # Penerima notifikasi -- t_user.id (bisa admin/guru/siswa,
    # tergantung siapa yang seharusnya menerima notifikasi ini).
    user_id = Column(
        Integer,
        ForeignKey("t_user.id"),
        nullable=False,
        index=True
    )

    title = Column(
        String(200),
        nullable=False
    )

    message = Column(
        Text,
        nullable=True
    )

    # Path frontend (mis. "/student/history") yang dibuka kalau
    # notifikasi ini diklik. Nullable -- boleh kosong kalau
    # notifikasi cuma informasi tanpa tujuan klik tertentu.
    link = Column(
        String(200),
        nullable=True
    )

    is_read = Column(
        Boolean,
        default=False,
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )


# =========================================================
# APP SETTING
#
# Tabel key-value generik untuk pengaturan yang bisa diubah
# admin lewat aplikasi (mis. model Ollama yang aktif), tanpa
# perlu edit file .env atau restart server. Kalau sebuah key
# tidak ada barisnya di sini, backend fallback ke default dari
# environment variable (lihat config.py).
# =========================================================

class AppSetting(Base):
    __tablename__ = "t_app_setting"

    key = Column(String, primary_key=True)

    value = Column(String, nullable=False)

    updated_at = Column(
        DateTime,
        default=utc_now,
        onupdate=utc_now
    )


# =========================================================
# STUDENT QUESTION BOOKMARK
# =========================================================

class StudentQuestionBookmark(Base):
    __tablename__ = "t_student_bookmark"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("t_student.id", ondelete="CASCADE"),
        nullable=False,
    )

    question_id = Column(
        Integer,
        ForeignKey("t_question.id", ondelete="CASCADE"),
        nullable=False,
    )

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    created_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("student_id", "question_id", name="uq_student_question_bookmark"),
        Index("idx_student_bookmark_student", "student_id"),
    )


# =========================================================
# AUDIT LOG AKTIVITAS ADMIN/GURU
# =========================================================

class AuditLog(Base):
    __tablename__ = "t_audit_log"

    id = Column(Integer, primary_key=True, index=True)

    actor_id = Column(
        Integer,
        ForeignKey("t_user.id", ondelete="SET NULL"),
        nullable=True,
    )

    actor_username = Column(String(100), nullable=True)
    actor_role = Column(String(30), nullable=True)
    action = Column(String(80), nullable=False, index=True)
    target_type = Column(String(60), nullable=True)
    target_id = Column(String(64), nullable=True)
    detail = Column(Text, nullable=True)

    organization_id = Column(
        Integer,
        ForeignKey("t_organization.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ip = Column(String(64), nullable=True)
    meta = Column(JSONB, nullable=True)

    created_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
        index=True,
    )

    __table_args__ = (
        Index("idx_audit_log_org_created", "organization_id", "created_at"),
    )