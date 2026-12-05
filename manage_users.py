"""Create or disable API users. There is no public sign-up, accounts are made here.

    python manage_users.py add someone@example.com
    python manage_users.py reset someone@example.com      # set a new password
    python manage_users.py disable someone@example.com
    python manage_users.py list
"""
import argparse
import getpass

from sqlalchemy import select

from auth import hash_password
from db import SessionLocal, User, init_db


def ask_password():
    password = getpass.getpass("Password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters")
        return None
    if password != getpass.getpass("Confirm password: "):
        print("Passwords don't match")
        return None
    return password


def add_user(db, email):
    if db.scalar(select(User).where(User.email == email)):
        print(f"{email} already exists")
        return

    password = ask_password()
    if not password:
        return

    db.add(User(email=email, password_hash=hash_password(password)))
    db.commit()
    print(f"Created {email}")


def reset_password(db, email):
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        print(f"No user {email}")
        return
    password = ask_password()
    if not password:
        return
    user.password_hash = hash_password(password)
    db.commit()
    print(f"Password updated for {email}")


def disable_user(db, email):
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        print(f"No user {email}")
        return
    user.is_active = False
    db.commit()
    print(f"Disabled {email}")


def list_users(db):
    for user in db.scalars(select(User).order_by(User.id)):
        state = "active" if user.is_active else "disabled"
        print(f"{user.id:3}  {user.email:30}  {state}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["add", "reset", "disable", "list"])
    parser.add_argument("email", nargs="?")
    args = parser.parse_args()

    if args.action in ("add", "reset", "disable") and not args.email:
        parser.error("email is required")

    init_db()
    with SessionLocal() as db:
        if args.action == "add":
            add_user(db, args.email.lower().strip())
        elif args.action == "reset":
            reset_password(db, args.email.lower().strip())
        elif args.action == "disable":
            disable_user(db, args.email.lower().strip())
        else:
            list_users(db)


if __name__ == "__main__":
    main()
