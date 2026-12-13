"""Sinkronisasi satu arah (read-only) dari Neon ke database kantor (app_staging / app_test)."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db_migrations  # noqa: E402
from scripts import backup_postgres  # noqa: E402


def _db_identity(url_str: str) -> tuple[str, int | None, str]:
    u = make_url(url_str)
    return ((u.host or "").lower(), u.port, (u.database or "").lower())


def _sync_target(dump_path: Path, target_url: str, label: str) -> None:
    backup_postgres.restore_backup(dump_path, target_url)
    eng = create_engine(target_url, pool_pre_ping=True)
    Session = sessionmaker(bind=eng)
    try:
        with Session() as db:
            migration_result = db_migrations.run_pending_migrations(db, eng)
        with eng.connect() as conn:
            ver = conn.execute(
                text("SELECT value FROM t_app_setting WHERE key = 'db_schema_version'")
            ).scalar()
            users = conn.execute(text("SELECT count(*) FROM t_user")).scalar()
            questions = conn.execute(text("SELECT count(*) FROM t_question")).scalar()
            tryouts = conn.execute(text("SELECT count(*) FROM t_tryout")).scalar()
        applied = migration_result.get("applied_versions") or []
        print(
            f"[SYNC {label}] OK: schema=v{ver}, applied={applied}, "
            f"users={users}, questions={questions}, tryouts={tryouts}"
        )
    finally:
        eng.dispose()


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env", override=False)
    parser = argparse.ArgumentParser(
        description="Sinkronisasi satu arah dari NEON_SOURCE_DATABASE_URL ke database kantor."
    )
    parser.add_argument(
        "--skip-test-db",
        action="store_true",
        help="Jangan ikut menyinkronkan database app_test.",
    )
    args = parser.parse_args()

    neon_url = os.getenv("NEON_SOURCE_DATABASE_URL", "").strip()
    target_url = os.getenv("DATABASE_URL", "").strip()
    if not neon_url:
        print("NEON_SOURCE_DATABASE_URL belum diatur.", file=sys.stderr)
        return 1
    if not target_url:
        print("DATABASE_URL target belum diatur.", file=sys.stderr)
        return 1
    if _db_identity(neon_url) == _db_identity(target_url):
        print(
            "DITOLAK: NEON_SOURCE_DATABASE_URL dan DATABASE_URL menunjuk database yang sama.",
            file=sys.stderr,
        )
        return 1

    with tempfile.TemporaryDirectory(prefix="tka-neon-sync-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        dump_path = backup_postgres.create_backup(
            tmp_path,
            keep=1,
            database_url=neon_url,
        )
        target_label = make_url(target_url).database or "target"
        _sync_target(dump_path, target_url, target_label)

        if not args.skip_test_db:
            admin_url = make_url(target_url).set(database="postgres")
            admin_eng = create_engine(admin_url, isolation_level="AUTOCOMMIT")
            try:
                with admin_eng.connect() as conn:
                    has_test = conn.execute(
                        text("SELECT 1 FROM pg_database WHERE datname = 'app_test'")
                    ).scalar()
            finally:
                admin_eng.dispose()
            if has_test:
                test_url = (
                    make_url(target_url)
                    .set(database="app_test")
                    .render_as_string(hide_password=False)
                )
                _sync_target(dump_path, test_url, "app_test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
