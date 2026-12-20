import argparse
import getpass
import sys

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import User
from app.security import hash_password

MIN_PASSWORD_LENGTH = 12


def create_admin(db: Session, email: str, password: str) -> User:
    normalized = TypeAdapter(EmailStr).validate_python(email).strip().lower()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
        )
    if db.scalar(select(User.id).where(User.email == normalized)) is not None:
        raise ValueError("Email already registered")
    user = User(email=normalized, password_hash=hash_password(password), role="admin")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-admin", help="Create an administrator")
    create.add_argument("email")
    args = parser.parse_args(argv)

    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        try:
            user = create_admin(db, args.email, password)
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
    print(f"Created administrator {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
