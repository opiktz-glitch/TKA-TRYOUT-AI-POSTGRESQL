import logging
from typing import Callable

from models import AppSetting
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

APP_VERSION = "2.0.0"
DB_SCHEMA_VERSION_KEY = "db_schema_version"

logger = logging.getLogger(__name__)


def _migrate_v1_core_columns(conn, inspector, tables: set[str]) -> None:
    if "t_attempt" in tables:
        attempt_cols = {c["name"] for c in inspector.get_columns("t_attempt")}
        if "tab_switches_count" not in attempt_cols:
            conn.execute(
                text(
                    "ALTER TABLE t_attempt ADD COLUMN tab_switches_count INTEGER NOT NULL DEFAULT 0"
                )
            )

    if "t_user" in tables:
        user_cols = {c["name"] for c in inspector.get_columns("t_user")}
        if "active_session_id" not in user_cols:
            conn.execute(text("ALTER TABLE t_user ADD COLUMN active_session_id VARCHAR"))
        if "active_session_expires_at" not in user_cols:
            conn.execute(
                text("ALTER TABLE t_user ADD COLUMN active_session_expires_at TIMESTAMP")
            )

    if "t_question" in tables:
        q_cols = {c["name"] for c in inspector.get_columns("t_question")}
        if "image_data" not in q_cols:
            conn.execute(text("ALTER TABLE t_question ADD COLUMN image_data BYTEA"))
        if "image_mime_type" not in q_cols:
            conn.execute(
                text("ALTER TABLE t_question ADD COLUMN image_mime_type VARCHAR(50)")
            )
        if "question_type" not in q_cols:
            conn.execute(
                text(
                    "ALTER TABLE t_question ADD COLUMN question_type VARCHAR(50) DEFAULT 'MULTIPLE_CHOICE'"
                )
            )
        if "true_label" not in q_cols:
            conn.execute(
                text(
                    "ALTER TABLE t_question ADD COLUMN true_label VARCHAR(50) DEFAULT 'Benar'"
                )
            )
        if "false_label" not in q_cols:
            conn.execute(
                text(
                    "ALTER TABLE t_question ADD COLUMN false_label VARCHAR(50) DEFAULT 'Salah'"
                )
            )


def _migrate_v2_question_indexes(conn, inspector, tables: set[str]) -> None:
    if "t_question" in tables:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_subject_id ON t_question (subject_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_question_type ON t_question (question_type)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_difficulty ON t_question (difficulty)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_is_active ON t_question (is_active)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_created_by ON t_question (created_by)"
            )
        )

    if "t_question_option" in tables:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_t_question_option_question_id ON t_question_option (question_id)"
            )
        )


def _migrate_v3_question_curriculum_metadata(conn, inspector, tables: set[str]) -> None:
    if "t_question" not in tables:
        return

    q_cols = {c["name"] for c in inspector.get_columns("t_question")}
    if "materi" not in q_cols:
        conn.execute(text("ALTER TABLE t_question ADD COLUMN materi VARCHAR(150)"))
    if "sub_materi" not in q_cols:
        conn.execute(text("ALTER TABLE t_question ADD COLUMN sub_materi VARCHAR(150)"))
    if "fase" not in q_cols:
        conn.execute(text("ALTER TABLE t_question ADD COLUMN fase VARCHAR(20)"))
    if "kelas" not in q_cols:
        conn.execute(text("ALTER TABLE t_question ADD COLUMN kelas VARCHAR(30)"))

    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_t_question_materi ON t_question (materi)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_t_question_sub_materi ON t_question (sub_materi)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_t_question_fase ON t_question (fase)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_t_question_kelas ON t_question (kelas)"))


def _migrate_v4_question_stimulus_layout(conn, inspector, tables: set[str]) -> None:
    if "t_question" not in tables:
        return

    q_cols = {c["name"] for c in inspector.get_columns("t_question")}
    if "stimulus_text" not in q_cols:
        conn.execute(text("ALTER TABLE t_question ADD COLUMN stimulus_text TEXT"))
    if "image_position" not in q_cols:
        conn.execute(
            text(
                "ALTER TABLE t_question ADD COLUMN image_position VARCHAR(30) DEFAULT 'AFTER_STIMULUS'"
            )
        )


def _migrate_v5_question_source(conn, inspector, tables: set[str]) -> None:
    if "t_question" not in tables:
        return

    q_cols = {c["name"] for c in inspector.get_columns("t_question")}
    if "source" not in q_cols:
        conn.execute(
            text("ALTER TABLE t_question ADD COLUMN source VARCHAR(30) DEFAULT 'MANUAL'")
        )

    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_t_question_source ON t_question (source)"))


def _migrate_v6_tryout_schedule_and_access_code(
    conn, inspector, tables: set[str]
) -> None:
    if "t_tryout" in tables:
        tryout_cols = {c["name"] for c in inspector.get_columns("t_tryout")}
        if "start_at" not in tryout_cols:
            conn.execute(text("ALTER TABLE t_tryout ADD COLUMN start_at TIMESTAMP"))
        if "end_at" not in tryout_cols:
            conn.execute(text("ALTER TABLE t_tryout ADD COLUMN end_at TIMESTAMP"))
        if "access_code" not in tryout_cols:
            conn.execute(
                text("ALTER TABLE t_tryout ADD COLUMN access_code VARCHAR(32)")
            )


def _migrate_v7_student_bookmark_table(
    conn, inspector, tables: set[str]
) -> None:
    if "t_student_bookmark" not in tables:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS t_student_bookmark (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER NOT NULL REFERENCES t_student(id) ON DELETE CASCADE,
                    question_id INTEGER NOT NULL REFERENCES t_question(id) ON DELETE CASCADE,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT uq_student_question_bookmark UNIQUE (student_id, question_id)
                )
                """
            )
        )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_student_bookmark_student ON t_student_bookmark (student_id)"
        )
    )


def _migrate_v8_audit_log_table(
    conn, inspector, tables: set[str]
) -> None:
    if "t_audit_log" not in tables:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS t_audit_log (
                    id SERIAL PRIMARY KEY,
                    actor_id INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                    actor_username VARCHAR(100) NULL,
                    actor_role VARCHAR(30) NULL,
                    action VARCHAR(80) NOT NULL,
                    target_type VARCHAR(60) NULL,
                    target_id VARCHAR(64) NULL,
                    detail TEXT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_t_audit_log_action ON t_audit_log (action)")
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_audit_log_created_at ON t_audit_log (created_at)"
        )
    )


MIGRATIONS: list[dict[str, object]] = [
    {
        "version": 1,
        "description": "Kolom sesi pengguna, tab switch tryout, tipe soal, dan gambar soal",
        "apply": _migrate_v1_core_columns,
    },
    {
        "version": 2,
        "description": "Index optimasi filter dan pagination Bank Soal",
        "apply": _migrate_v2_question_indexes,
    },
    {
        "version": 3,
        "description": "Metadata kurikulum soal (materi, sub_materi, fase, kelas) dan index",
        "apply": _migrate_v3_question_curriculum_metadata,
    },
    {
        "version": 4,
        "description": "Kolom stimulus_text dan image_position pada t_question untuk variasi tata letak soal",
        "apply": _migrate_v4_question_stimulus_layout,
    },
    {
        "version": 5,
        "description": "Kolom source pada t_question untuk membedakan soal Manual, AI, Dokumen, dan Gambar",
        "apply": _migrate_v5_question_source,
    },
    {
        "version": 6,
        "description": "Kolom jadwal buka-tutup (start_at, end_at) dan PIN/token (access_code) pada t_tryout",
        "apply": _migrate_v6_tryout_schedule_and_access_code,
    },
    {
        "version": 7,
        "description": "Tabel bookmark soal siswa (t_student_bookmark) untuk latihan mandiri",
        "apply": _migrate_v7_student_bookmark_table,
    },
    {
        "version": 8,
        "description": "Tabel audit log aktivitas admin/guru (t_audit_log)",
        "apply": _migrate_v8_audit_log_table,
    },
]

TARGET_DB_SCHEMA_VERSION: int = int(MIGRATIONS[-1]["version"])


def get_current_schema_version(db: Session) -> int:
    setting = (
        db.query(AppSetting)
        .filter(AppSetting.key == DB_SCHEMA_VERSION_KEY)
        .first()
    )
    if not setting or not setting.value:
        return 0
    try:
        version = int(setting.value)
        return max(0, version)
    except ValueError:
        return 0


def get_schema_status(db: Session) -> dict:
    current_version = get_current_schema_version(db)
    pending = [
        {"version": m["version"], "description": m["description"]}
        for m in MIGRATIONS
        if int(m["version"]) > current_version
    ]
    return {
        "app_version": APP_VERSION,
        "current_version": current_version,
        "target_version": TARGET_DB_SCHEMA_VERSION,
        "needs_update": current_version < TARGET_DB_SCHEMA_VERSION,
        "pending_migrations": pending,
    }


def run_pending_migrations(db: Session, engine) -> dict:
    current_version = get_current_schema_version(db)
    pending = [m for m in MIGRATIONS if int(m["version"]) > current_version]
    applied_versions: list[int] = []

    if pending:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        with engine.begin() as conn:
            for migration in pending:
                apply_fn: Callable = migration["apply"]  # type: ignore[assignment]
                apply_fn(conn, inspector, tables)
                applied_versions.append(int(migration["version"]))

        setting = (
            db.query(AppSetting)
            .filter(AppSetting.key == DB_SCHEMA_VERSION_KEY)
            .first()
        )
        if setting:
            setting.value = str(TARGET_DB_SCHEMA_VERSION)
        else:
            db.add(
                AppSetting(
                    key=DB_SCHEMA_VERSION_KEY,
                    value=str(TARGET_DB_SCHEMA_VERSION),
                )
            )
        db.commit()

    return {
        "updated_from": current_version,
        "current_version": TARGET_DB_SCHEMA_VERSION,
        "target_version": TARGET_DB_SCHEMA_VERSION,
        "applied_versions": applied_versions,
        "message": (
            f"Skema database berhasil diperbarui ke versi v{TARGET_DB_SCHEMA_VERSION}."
            if applied_versions
            else f"Skema database sudah berada pada versi terbaru (v{TARGET_DB_SCHEMA_VERSION})."
        ),
    }
