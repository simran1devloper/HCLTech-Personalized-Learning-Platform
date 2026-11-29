"""Give (or remove) an access role from the command line:   python scripts/grant_admin.py <email> [--role admin|reviewer] [--revoke]

This is how the FIRST administrator is created: no API can do it. Run from backend/. It uses the database configured in .env, so check
the "Database:" line it prints. The person must already have an account."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlalchemy as sa  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.domains.admin import audit  # noqa: E402
from app.domains.admin.users import ASSIGNABLE_ROLES  # noqa: E402
from app.infrastructure.database import tables as T  # noqa: E402
from app.infrastructure.database.roles import RoleRepository  # noqa: E402
from app.infrastructure.database.session import get_database  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email")
    parser.add_argument("--role", choices=ASSIGNABLE_ROLES, default="admin")
    parser.add_argument("--revoke", action="store_true", help="remove the role instead")
    args = parser.parse_args()

    s = get_settings()
    db = get_database()
    where = "PostgreSQL (DATABASE_URL)" if s.STORE_BACKEND == "postgres" else f"SQLite ({s.DATABASE_PATH})"
    print(f"Database: {where}")
    with db.begin() as c:
        user = c.execute(sa.select(T.users.c.id).where(sa.func.lower(T.users.c.email) == args.email.strip().lower())).first()
    if not user:
        print("FAILED: no account with that email in this database. Register in the app first.")
        return 1
    roles = RoleRepository(db)
    (roles.revoke if args.revoke else roles.grant)(user.id, args.role)
    with db.begin() as c:
        audit.record(c, None, "role.revoke" if args.revoke else "role.grant", "user", user.id, {"role": args.role, "via": "command line"})
    print(f"OK  {args.role} role {'removed' if args.revoke else 'granted'}. Roles now: {', '.join(sorted(roles.roles_of(user.id)))}")
    if s.has_public_secret:
        print("WARNING: SECRET_KEY is a sample value. The admin screens stay switched off until you set a new one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
