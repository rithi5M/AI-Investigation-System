import os
from getpass import getpass
from sqlalchemy import select
from sqlalchemy.engine import URL

url = URL.create(
    "postgresql+psycopg",
    username="investigation_app",
    password=os.environ["AI_INVESTIGATION_DB_PASSWORD"],
    host="127.0.0.1",
    port=55440,
    database="investigation_db",
)
os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)

from app.db import SessionLocal
from app.models import User
from app.security import hash_password

with SessionLocal() as db:
    admins = db.execute(
        select(User).where(User.role == "administrator")
    ).scalars().all()

    if admins:
        raise SystemExit("An administrator already exists. No changes made.")

    username = input("Choose administrator username: ").strip()
    if not username or len(username) > 80:
        raise SystemExit("Username must contain 1 to 80 characters.")

    existing = db.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()
    if existing:
        raise SystemExit("That username already exists.")

    password = getpass("Choose password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")

    if password != confirm:
        raise SystemExit("Passwords do not match.")

    password_hash = hash_password(password)

    db.add(User(
        username=username,
        password_hash=password_hash,
        role="administrator",
        is_active=True,
    ))
    db.commit()

    print("Administrator account created successfully.")
    print("Username:", username)
    print("Role: administrator")
