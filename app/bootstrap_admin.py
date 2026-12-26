from getpass import getpass
from sqlalchemy import select
from app.db import Base, engine, SessionLocal
from app.models import User
from app.security import hash_password

def main():
    Base.metadata.create_all(bind=engine)
    username = input("Administrator username: ").strip()
    if not username:
        raise SystemExit("Username cannot be blank.")
    password = getpass("Administrator password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        raise SystemExit(str(exc))
    with SessionLocal() as db:
        existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if existing:
            raise SystemExit("That username already exists.")
        db.add(User(username=username, password_hash=password_hash, role="administrator", is_active=True))
        db.commit()
    print("Administrator account created.")

if __name__ == "__main__":
    main()
