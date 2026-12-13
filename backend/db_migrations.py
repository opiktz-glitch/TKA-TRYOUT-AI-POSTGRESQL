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


def _migrate_v9_multi_tenant_foundation(
    conn, inspector, tables: set[str]
) -> None:
    # 1. Tabel organisasi, permintaan gabung, dan pengajuan organisasi
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_organization (
                id SERIAL PRIMARY KEY,
                slug VARCHAR(80) NOT NULL UNIQUE,
                name VARCHAR(150) NOT NULL,
                org_type VARCHAR(20) NOT NULL DEFAULT 'SCHOOL',
                join_code VARCHAR(32) NULL UNIQUE,
                plan VARCHAR(30) NOT NULL DEFAULT 'FREE',
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_organization_slug ON t_organization (slug)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_organization_join_code ON t_organization (join_code)"
        )
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_join_request (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                requested_role VARCHAR(20) NOT NULL DEFAULT 'SISWA',
                status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                note TEXT NULL,
                reviewed_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                reviewed_at TIMESTAMP NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_join_request_pending_user ON t_join_request (user_id) WHERE status = 'PENDING'"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_join_request_org_status ON t_join_request (organization_id, status)"
        )
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_org_application (
                id SERIAL PRIMARY KEY,
                applicant_user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                org_name VARCHAR(150) NOT NULL,
                org_type VARCHAR(20) NOT NULL DEFAULT 'SCHOOL',
                desired_slug VARCHAR(80) NULL,
                note TEXT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                reviewed_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                reviewed_at TIMESTAMP NULL,
                reject_reason TEXT NULL,
                created_org_id INTEGER NULL REFERENCES t_organization(id) ON DELETE SET NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_org_application_pending_user ON t_org_application (applicant_user_id) WHERE status = 'PENDING'"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_org_application_status ON t_org_application (status)"
        )
    )

    # 2. Seed organisasi bawaan: Platform dan Sekolah Utama
    conn.execute(
        text(
            """
            INSERT INTO t_organization (slug, name, org_type, plan, is_active, created_at)
            VALUES ('platform', 'Platform', 'PLATFORM', 'INTERNAL', TRUE, CURRENT_TIMESTAMP)
            ON CONFLICT (slug) DO NOTHING
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO t_organization (slug, name, org_type, plan, is_active, created_at)
            VALUES ('sekolah-utama', 'Sekolah Utama', 'SCHOOL', 'FREE', TRUE, CURRENT_TIMESTAMP)
            ON CONFLICT (slug) DO NOTHING
            """
        )
    )

    platform_id = conn.execute(
        text("SELECT id FROM t_organization WHERE slug = 'platform'")
    ).scalar_one()
    default_school_id = conn.execute(
        text("SELECT id FROM t_organization WHERE slug = 'sekolah-utama'")
    ).scalar_one()

    # 3. Tambah kolom multi-tenant pada tabel yang sudah ada (idempoten)
    user_ddl = [
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS organization_id INTEGER NULL REFERENCES t_organization(id) ON DELETE RESTRICT",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS is_super_admin BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS email VARCHAR(255) NULL",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(30) NOT NULL DEFAULT 'LOCAL'",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS external_subject VARCHAR(255) NULL",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS org_role VARCHAR(30) NULL",
        "CREATE INDEX IF NOT EXISTS ix_t_user_organization_id ON t_user (organization_id)",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_user_email_lower ON t_user (LOWER(email)) WHERE email IS NOT NULL",
    ]
    for stmt in user_ddl:
        conn.execute(text(stmt))

    for tbl in ("t_question", "t_tryout", "t_practice"):
        conn.execute(
            text(
                f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS organization_id INTEGER NULL REFERENCES t_organization(id) ON DELETE RESTRICT"
            )
        )
        conn.execute(
            text(
                f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS visibility VARCHAR(20) NOT NULL DEFAULT 'ORG'"
            )
        )
        conn.execute(
            text(
                f"CREATE INDEX IF NOT EXISTS ix_{tbl}_organization_id ON {tbl} (organization_id)"
            )
        )

    conn.execute(
        text(
            "ALTER TABLE t_question ADD COLUMN IF NOT EXISTS source_question_id INTEGER NULL REFERENCES t_question(id) ON DELETE SET NULL"
        )
    )

    for tbl in ("t_attempt", "t_practice_attempt", "t_student_bookmark"):
        conn.execute(
            text(
                f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS organization_id INTEGER NULL REFERENCES t_organization(id) ON DELETE RESTRICT"
            )
        )
        conn.execute(
            text(
                f"CREATE INDEX IF NOT EXISTS ix_{tbl}_organization_id ON {tbl} (organization_id)"
            )
        )

    audit_ddl = [
        "ALTER TABLE t_audit_log ADD COLUMN IF NOT EXISTS organization_id INTEGER NULL REFERENCES t_organization(id) ON DELETE SET NULL",
        "ALTER TABLE t_audit_log ADD COLUMN IF NOT EXISTS ip VARCHAR(64) NULL",
        "ALTER TABLE t_audit_log ADD COLUMN IF NOT EXISTS meta JSONB NULL",
        "CREATE INDEX IF NOT EXISTS ix_t_audit_log_organization_id ON t_audit_log (organization_id)",
        "CREATE INDEX IF NOT EXISTS idx_audit_log_org_created ON t_audit_log (organization_id, created_at)",
    ]
    for stmt in audit_ddl:
        conn.execute(text(stmt))

    # 4. Backfill data lama ke Platform (admin utama) & Sekolah Utama (lainnya)
    conn.execute(
        text(
            """
            UPDATE t_user
            SET is_super_admin = TRUE,
                organization_id = :platform_id
            WHERE UPPER(role) = 'ADMIN'
              AND organization_id IS NULL
            """
        ),
        {"platform_id": platform_id},
    )
    conn.execute(
        text(
            """
            UPDATE t_user
            SET organization_id = :school_id
            WHERE organization_id IS NULL
            """
        ),
        {"school_id": default_school_id},
    )

    for tbl in (
        "t_question",
        "t_tryout",
        "t_practice",
        "t_attempt",
        "t_practice_attempt",
        "t_student_bookmark",
        "t_audit_log",
    ):
        conn.execute(
            text(
                f"""
                UPDATE {tbl}
                SET organization_id = :school_id
                WHERE organization_id IS NULL
                """
            ),
            {"school_id": default_school_id},
        )


def _migrate_v10_auth_email_and_sessions(
    conn, inspector, tables: set[str]
) -> None:
    conn.execute(
        text(
            "ALTER TABLE t_organization ADD COLUMN IF NOT EXISTS join_policy VARCHAR(20) NOT NULL DEFAULT 'APPROVAL'"
        )
    )
    for stmt in (
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMP NULL",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE",
    ):
        conn.execute(text(stmt))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_email_verification_token (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                token_hash VARCHAR(128) NOT NULL UNIQUE,
                purpose VARCHAR(30) NOT NULL DEFAULT 'VERIFY_EMAIL',
                expires_at TIMESTAMP NOT NULL,
                used_at TIMESTAMP NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_email_verification_token_user_id ON t_email_verification_token (user_id)"
        )
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_email_outbox (
                id SERIAL PRIMARY KEY,
                to_email VARCHAR(255) NOT NULL,
                template VARCHAR(60) NOT NULL,
                payload JSONB NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                sent_at TIMESTAMP NULL
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_email_outbox_status ON t_email_outbox (status)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_email_outbox_to_email ON t_email_outbox (to_email)"
        )
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_refresh_token (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                token_hash VARCHAR(128) NOT NULL UNIQUE,
                device VARCHAR(120) NULL,
                expires_at TIMESTAMP NOT NULL,
                revoked_at TIMESTAMP NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_refresh_token_user_id ON t_refresh_token (user_id)"
        )
    )


def _migrate_v11_org_invites_and_metadata(
    conn, inspector, tables: set[str]
) -> None:
    for stmt in (
        "ALTER TABLE t_organization ADD COLUMN IF NOT EXISTS allow_public_content BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE t_organization ADD COLUMN IF NOT EXISTS allow_content_sharing BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE t_organization ADD COLUMN IF NOT EXISTS ai_daily_limit INTEGER NULL",
        "ALTER TABLE t_org_application ADD COLUMN IF NOT EXISTS city VARCHAR(100) NULL",
        "ALTER TABLE t_org_application ADD COLUMN IF NOT EXISTS whatsapp VARCHAR(30) NULL",
        "ALTER TABLE t_org_application ADD COLUMN IF NOT EXISTS estimated_members INTEGER NULL",
    ):
        conn.execute(text(stmt))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_org_invite (
                id SERIAL PRIMARY KEY,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                token_hash VARCHAR(128) NOT NULL UNIQUE,
                role VARCHAR(20) NOT NULL DEFAULT 'SISWA',
                invited_email VARCHAR(255) NULL,
                max_uses INTEGER NOT NULL DEFAULT 1,
                used_count INTEGER NOT NULL DEFAULT 0,
                expires_at TIMESTAMP NOT NULL,
                created_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                revoked_at TIMESTAMP NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_org_invite_organization_id ON t_org_invite (organization_id)"
        )
    )


def _migrate_v12_classes_and_assignments(
    conn, inspector, tables: set[str]
) -> None:
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_class (
                id SERIAL PRIMARY KEY,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                name VARCHAR(100) NOT NULL,
                academic_year VARCHAR(30) NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_t_class_organization_id ON t_class (organization_id)")
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_class_member (
                id SERIAL PRIMARY KEY,
                class_id INTEGER NOT NULL REFERENCES t_class(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_class_member UNIQUE (class_id, user_id)
            )
            """
        )
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_t_class_member_user_id ON t_class_member (user_id)")
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_class_teacher (
                id SERIAL PRIMARY KEY,
                class_id INTEGER NOT NULL REFERENCES t_class(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES t_user(id) ON DELETE CASCADE,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_class_teacher UNIQUE (class_id, user_id)
            )
            """
        )
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_t_class_teacher_user_id ON t_class_teacher (user_id)")
    )

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_tryout_assignment (
                id SERIAL PRIMARY KEY,
                tryout_id INTEGER NOT NULL REFERENCES t_tryout(id) ON DELETE CASCADE,
                class_id INTEGER NOT NULL REFERENCES t_class(id) ON DELETE CASCADE,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                start_at TIMESTAMP NULL,
                end_at TIMESTAMP NULL,
                max_attempts INTEGER NULL,
                created_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_tryout_class_assignment UNIQUE (tryout_id, class_id)
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_tryout_assignment_org_id ON t_tryout_assignment (organization_id)"
        )
    )


def _migrate_v13_content_sharing_and_moderation(
    conn, inspector, tables: set[str]
) -> None:
    conn.execute(
        text(
            "ALTER TABLE t_tryout ADD COLUMN IF NOT EXISTS source_tryout_id INTEGER NULL REFERENCES t_tryout(id) ON DELETE SET NULL"
        )
    )
    conn.execute(
        text(
            "ALTER TABLE t_practice ADD COLUMN IF NOT EXISTS source_practice_id INTEGER NULL REFERENCES t_practice(id) ON DELETE SET NULL"
        )
    )
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_content_share_request (
                id SERIAL PRIMARY KEY,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                content_type VARCHAR(20) NOT NULL,
                content_id INTEGER NOT NULL,
                requested_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                note TEXT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                reviewed_by INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                reviewed_at TIMESTAMP NULL,
                reject_reason TEXT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_content_share_request_org_id ON t_content_share_request (organization_id)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_share_req_type_status ON t_content_share_request (content_type, status)"
        )
    )


def _migrate_v14_ai_quota_and_privacy(
    conn, inspector, tables: set[str]
) -> None:
    conn.execute(
        text(
            "ALTER TABLE t_user ADD COLUMN IF NOT EXISTS leaderboard_opt_out BOOLEAN NOT NULL DEFAULT FALSE"
        )
    )
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_ai_usage_log (
                id SERIAL PRIMARY KEY,
                organization_id INTEGER NOT NULL REFERENCES t_organization(id) ON DELETE CASCADE,
                user_id INTEGER NULL REFERENCES t_user(id) ON DELETE SET NULL,
                action VARCHAR(50) NOT NULL DEFAULT 'GENERATE',
                usage_date DATE NOT NULL DEFAULT CURRENT_DATE,
                count INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_ai_usage_org_date ON t_ai_usage_log (organization_id, usage_date)"
        )
    )


RLS_CONTENT_TABLES: tuple[str, ...] = (
    "t_question",
    "t_tryout",
    "t_practice",
)

RLS_ORG_TABLES: tuple[str, ...] = (
    "t_join_request",
    "t_org_invite",
    "t_class",
    "t_tryout_assignment",
    "t_content_share_request",
    "t_ai_usage_log",
    "t_practice_attempt",
    "t_attempt",
    "t_student_bookmark",
    "t_audit_log",
)


def _migrate_v15_postgresql_rls(conn, inspector, tables: set[str]) -> None:
    """Aktifkan PostgreSQL Row-Level Security (RLS) pada tabel ber-organization_id.

    Catatan keamanan:
    - Kebijakan aktif saat `app.rls_enforced = 'true'` (di-set transaction-local
      oleh `apply_rls_context()` di `get_current_user`).
    - Super Admin (`app.is_super_admin = 'true'`) mendapat akses lintas organisasi.
    - Tabel konten (`t_question`, `t_tryout`, `t_practice`) mengizinkan SELECT pada
      konten `PUBLIC`, sementara INSERT/UPDATE/DELETE tetap dibatasi ke `current_org`.
    """
    if conn.dialect.name != "postgresql":
        return

    current_org_expr = (
        "organization_id = NULLIF(current_setting('app.current_org', true), '')::integer"
    )
    bypass_or_super = (
        "current_setting('app.rls_enforced', true) IS DISTINCT FROM 'true' "
        "OR current_setting('app.is_super_admin', true) = 'true'"
    )

    for tbl in RLS_CONTENT_TABLES:
        if tbl not in tables:
            continue
        conn.execute(text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY"))
        conn.execute(text(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY"))

        conn.execute(text(f"DROP POLICY IF EXISTS tka_rls_select ON {tbl}"))
        conn.execute(text(f"DROP POLICY IF EXISTS tka_rls_insert ON {tbl}"))
        conn.execute(text(f"DROP POLICY IF EXISTS tka_rls_update ON {tbl}"))
        conn.execute(text(f"DROP POLICY IF EXISTS tka_rls_delete ON {tbl}"))

        conn.execute(
            text(
                f"""
                CREATE POLICY tka_rls_select ON {tbl}
                FOR SELECT
                USING ({bypass_or_super} OR visibility = 'PUBLIC' OR {current_org_expr})
                """
            )
        )
        conn.execute(
            text(
                f"""
                CREATE POLICY tka_rls_insert ON {tbl}
                FOR INSERT
                WITH CHECK ({bypass_or_super} OR {current_org_expr})
                """
            )
        )
        conn.execute(
            text(
                f"""
                CREATE POLICY tka_rls_update ON {tbl}
                FOR UPDATE
                USING ({bypass_or_super} OR {current_org_expr})
                WITH CHECK ({bypass_or_super} OR {current_org_expr})
                """
            )
        )
        conn.execute(
            text(
                f"""
                CREATE POLICY tka_rls_delete ON {tbl}
                FOR DELETE
                USING ({bypass_or_super} OR {current_org_expr})
                """
            )
        )

    for tbl in RLS_ORG_TABLES:
        if tbl not in tables:
            continue
        conn.execute(text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY"))
        conn.execute(text(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY"))

        conn.execute(text(f"DROP POLICY IF EXISTS tka_rls_all ON {tbl}"))
        conn.execute(
            text(
                f"""
                CREATE POLICY tka_rls_all ON {tbl}
                FOR ALL
                USING ({bypass_or_super} OR {current_org_expr})
                WITH CHECK ({bypass_or_super} OR {current_org_expr})
                """
            )
        )


def _migrate_v16_user_ai_config(conn, inspector, tables: set[str]) -> None:
    """Tambah tabel t_user_ai_config untuk konfigurasi AI pribadi (BYOK) per Admin/Guru."""
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS t_user_ai_config (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL UNIQUE REFERENCES t_user(id) ON DELETE CASCADE,
                preset VARCHAR(30) NOT NULL DEFAULT 'GEMINI',
                base_url VARCHAR(500) NULL,
                model VARCHAR(200) NULL,
                vision_model VARCHAR(200) NULL,
                api_key_encrypted TEXT NULL,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_t_user_ai_config_user_id ON t_user_ai_config (user_id)"
        )
    )


def _migrate_v17_question_code(conn, inspector, tables: set[str]) -> None:
    """Tambah kolom question_code unik per organisasi di t_question + backfill data lama."""
    if "t_question" not in tables:
        return

    q_cols = {c["name"] for c in inspector.get_columns("t_question")}
    if "question_code" not in q_cols:
        conn.execute(
            text("ALTER TABLE t_question ADD COLUMN IF NOT EXISTS question_code VARCHAR(40)")
        )

    # Backfill soal lama yang belum punya question_code dengan format <KODE_MAPEL>-<ID 4 digit>
    conn.execute(
        text(
            """
            UPDATE t_question AS q
            SET question_code = UPPER(
                REGEXP_REPLACE(COALESCE(s.code, 'SOAL'), '[^A-Za-z0-9]+', '', 'g')
            ) || '-' || LPAD(q.id::text, 4, '0')
            FROM t_subject AS s
            WHERE q.subject_id = s.id
              AND (q.question_code IS NULL OR BTRIM(q.question_code) = '')
            """
        )
    )
    conn.execute(
        text(
            """
            UPDATE t_question
            SET question_code = 'SOAL-' || LPAD(id::text, 4, '0')
            WHERE question_code IS NULL OR BTRIM(question_code) = ''
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_t_question_question_code ON t_question (question_code)"
        )
    )
    conn.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_question_org_code_lower
            ON t_question (organization_id, LOWER(question_code))
            WHERE question_code IS NOT NULL AND organization_id IS NOT NULL
            """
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
    {
        "version": 9,
        "description": "Fondasi multi-tenant: t_organization, t_join_request, t_org_application, kolom tenant & backfill",
        "apply": _migrate_v9_multi_tenant_foundation,
    },
    {
        "version": 10,
        "description": "Auth publik & email: token_version, verifikasi email, t_email_outbox, t_refresh_token",
        "apply": _migrate_v10_auth_email_and_sessions,
    },
    {
        "version": 11,
        "description": "Undangan organisasi (t_org_invite) dan metadata pengajuan/kebijakan organisasi",
        "apply": _migrate_v11_org_invites_and_metadata,
    },
    {
        "version": 12,
        "description": "Kelas (t_class, t_class_member, t_class_teacher) dan penugasan tryout (t_tryout_assignment)",
        "apply": _migrate_v12_classes_and_assignments,
    },
    {
        "version": 13,
        "description": "Berbagi konten PUBLIC, moderasi (t_content_share_request), dan pelacakan clone",
        "apply": _migrate_v13_content_sharing_and_moderation,
    },
    {
        "version": 14,
        "description": "Kuota AI per organisasi (t_ai_usage_log) dan privasi leaderboard_opt_out",
        "apply": _migrate_v14_ai_quota_and_privacy,
    },
    {
        "version": 15,
        "description": "PostgreSQL Row-Level Security (RLS) pada tabel ber-organization_id",
        "apply": _migrate_v15_postgresql_rls,
    },
    {
        "version": 16,
        "description": "Konfigurasi AI pribadi (BYOK) per Admin/Guru (t_user_ai_config)",
        "apply": _migrate_v16_user_ai_config,
    },
    {
        "version": 17,
        "description": "Kode/nomor soal unik per organisasi (question_code + unique index multi-tenant)",
        "apply": _migrate_v17_question_code,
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
