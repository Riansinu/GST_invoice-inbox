"""Create a user with a password entered through a hidden terminal prompt."""

import argparse
from getpass import getpass

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.config import get_settings
from app.db.enums import UserRole
from app.db.session import make_engine, make_session_factory
from app.db.users import User


def main() -> int:
    """Prompt for a password, then create the requested account."""
    parser = argparse.ArgumentParser(description="Create a GST Invoice Inbox user")
    parser.add_argument("username")
    parser.add_argument("--role", choices=[role.value for role in UserRole], default="staff")
    args = parser.parse_args()
    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")
    if not password or password != confirmation:
        parser.error("Passwords must be non-empty and match.")

    settings = get_settings()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    try:
        with factory() as session:
            existing = session.scalar(select(User.id).where(User.username == args.username))
            if existing is not None:
                parser.error("That username already exists.")
            session.add(
                User(
                    username=args.username,
                    password_hash=hash_password(password),
                    role=UserRole(args.role),
                )
            )
            session.commit()
    finally:
        engine.dispose()
    print(f"Created {args.role} account for {args.username}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
