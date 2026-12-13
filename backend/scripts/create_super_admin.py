"""Skrip CLI server untuk membuat atau mempromosikan akun Super Admin.

Penggunaan (dari folder backend):
  python -m scripts.create_super_admin --username admin --email admin@contoh.id --password "..."
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from auth import bump_token_version, hash_password  # noqa: E402
from database import SessionLocal, utc_now  # noqa: E402
from models import Organization, User  # noqa: E402
from roles import Role  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Buat/promosikan akun Super Admin.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--full-name", default="Super Admin")
    args = parser.parse_args()

    if len(args.password) < 8:
        print("[GAGAL] Password minimal 8 karakter.")
        return 1

    db = SessionLocal()
    try:
        platform = db.query(Organization).filter(Organization.slug == "platform").first()
        if not platform:
            print("[GAGAL] Organisasi Platform belum tersedia. Jalankan migrasi v9+ dulu.")
            return 1

        email = args.email.strip().lower()
        user = db.query(User).filter(User.username == args.username.strip()).first()
        if user:
            user.role = Role.ADMIN
            user.is_super_admin = True
            user.is_active = True
            user.organization_id = platform.id
            user.email = email
            user.email_verified_at = user.email_verified_at or utc_now()
            user.password_hash = hash_password(args.password)
            bump_token_version(user)
            action = "dipromosikan"
        else:
            user = User(
                username=args.username.strip(),
                password_hash=hash_password(args.password),
                full_name=args.full_name.strip(),
                role=Role.ADMIN,
                is_super_admin=True,
                is_active=True,
                organization_id=platform.id,
                email=email,
                email_verified_at=utc_now(),
            )
            db.add(user)
            action = "dibuat"

        db.commit()
        print(f"[SUKSES] Akun Super Admin '{user.username}' berhasil {action}.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
