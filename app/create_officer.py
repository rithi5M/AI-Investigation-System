
from getpass import getpass

from sqlalchemy import select

from app.db import SessionLocal
from app.models import User
from app.security import hash_password, verify_password
from app.audit import append_audit


def main():
    db = SessionLocal()

    try:
        print("\n=== CREATE INVESTIGATING OFFICER ===")

        admin_username = input("Administrator username: ").strip()
        admin_password = getpass("Administrator password: ")

        admin = db.execute(
            select(User).where(User.username == admin_username)
        ).scalar_one_or_none()

        if (
            admin is None
            or not admin.is_active
            or admin.role != "administrator"
            or not verify_password(admin.password_hash, admin_password)
        ):
            print("Invalid administrator credentials.")
            return

        username = input("New officer username: ").strip()

        if not username:
            print("Username cannot be empty.")
            return

        existing = db.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none()

        if existing:
            print("Username already exists.")
            return

        password = getpass("Officer password (minimum 12 characters): ")
        confirm = getpass("Confirm officer password: ")

        if password != confirm:
            print("Passwords do not match.")
            return

        password_hash = hash_password(password)

        officer = User(
            username=username,
            password_hash=password_hash,
            role="investigating_officer",
            is_active=True,
        )

        db.add(officer)
        db.flush()

        append_audit(
            db,
            admin.id,
            "officer.created",
            {
                "officer_id": officer.id,
                "username": officer.username,
            },
        )

        db.commit()

        print("\nOfficer account created successfully!")

    except ValueError as error:
        db.rollback()
        print(f"Error: {error}")

    except Exception:
        db.rollback()
        print("Officer creation failed. No changes were saved.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
