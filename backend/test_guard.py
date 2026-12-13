"""Pengaman konfigurasi tes agar runner tidak pernah menyentuh database produksi."""

import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def _db_identity(database_url: str) -> tuple[str, int | None, str]:
    url = make_url(database_url)
    return (
        (url.host or "").lower(),
        url.port,
        (url.database or "").lower(),
    )


def _masked_db_summary(database_url: str) -> str:
    url = make_url(database_url)
    host = url.host or "localhost"
    port = f":{url.port}" if url.port else ""
    db_name = url.database or "-"
    return f"{host}{port}/{db_name}"


def validate_test_environment(
    backend_dir: Path,
    env_file: str | None = None,
) -> tuple[str, str]:
    """
    Pastikan ENV_FILE menunjuk ke .env.test yang terisolasi dari database .env utama.
    Mengembalikan (env_file_name, masked_target_summary) jika aman, atau raise RuntimeError.
    """
    selected_env = (env_file or os.environ.get("ENV_FILE", "")).strip()
    if selected_env != ".env.test":
        raise RuntimeError(
            "ENV_FILE wajib diatur ke '.env.test' saat menjalankan tes backend "
            f"(saat ini: '{selected_env or '<kosong>'}')."
        )

    test_env_path = backend_dir / selected_env
    if not test_env_path.is_file():
        raise RuntimeError(
            f"File konfigurasi tes tidak ditemukan: {test_env_path}. "
            "Salin backend/.env.test.example menjadi backend/.env.test dan isi "
            "DATABASE_URL khusus database tes/staging yang terisolasi."
        )

    test_values = dotenv_values(test_env_path)
    test_db_url = (test_values.get("DATABASE_URL") or "").strip()
    if not test_db_url:
        raise RuntimeError(
            "DATABASE_URL di backend/.env.test belum diisi."
        )
    if not test_db_url.startswith(("postgresql://", "postgresql+psycopg2://")):
        raise RuntimeError(
            "DATABASE_URL di backend/.env.test harus berupa URL PostgreSQL."
        )

    test_identity = _db_identity(test_db_url)
    prod_env_path = backend_dir / ".env"
    if prod_env_path.is_file():
        prod_values = dotenv_values(prod_env_path)
        prod_db_url = (prod_values.get("DATABASE_URL") or "").strip()
        if prod_db_url and prod_db_url.startswith(
            ("postgresql://", "postgresql+psycopg2://")
        ):
            if _db_identity(prod_db_url) == test_identity:
                raise RuntimeError(
                    "DITOLAK: DATABASE_URL di backend/.env.test sama dengan "
                    "DATABASE_URL di backend/.env (produksi/default). "
                    "Gunakan database atau branch Neon terpisah khusus tes."
                )

    db_name = test_identity[2]
    confirmed = (test_values.get("TEST_DATABASE_CONFIRMED") or "").strip().lower()
    looks_like_test_db = any(
        token in db_name for token in ("test", "staging", "dev", "sandbox")
    )
    if not looks_like_test_db and confirmed != "true":
        raise RuntimeError(
            "DITOLAK: Nama database tes tidak mengandung 'test'/'staging' dan "
            "TEST_DATABASE_CONFIRMED=true belum diset di backend/.env.test."
        )

    return selected_env, _masked_db_summary(test_db_url)


def main() -> int:
    backend_dir = Path(__file__).resolve().parent
    try:
        env_name, summary = validate_test_environment(backend_dir)
    except (RuntimeError, ValueError) as exc:
        print(f"[PENGAMAN TES] {exc}", file=sys.stderr)
        return 1
    print(f"[PENGAMAN TES] OK -> {env_name} ({summary})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
