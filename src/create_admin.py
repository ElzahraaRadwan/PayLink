from getpass import getpass
from uuid import uuid4

from sqlalchemy.orm import Session

from .database import SessionLocal, create_database
from .accountswallet.models import User, Wallet
from .accountswallet.repository import get_user_by_phone
from .accountswallet.security import hash_password


def main():
    create_database()

    db: Session = SessionLocal()

    try:
        existing_admin = (
            db.query(User)
            .filter(User.role == "admin")
            .first()
        )

        if existing_admin:
            print("An admin account already exists.")
            return

        full_name = input("Admin full name: ").strip()
        phone = input("Admin phone: ").strip()
        password = getpass("Admin password (minimum 8 characters): ")

        if len(password) < 8:
            print("Password must be at least 8 characters.")
            return

        if get_user_by_phone(db, phone):
            print("This phone number is already registered.")
            return

        user = User(
            id=str(uuid4()),
            full_name=full_name,
            phone=phone,
            hashed_password=hash_password(password),
            role="admin",
            verification_level="verified",
            is_blocked=False
        )

        wallet = Wallet(
            id=str(uuid4()),
            user_id=user.id,
            currency="EGP"
        )

        db.add(user)
        db.add(wallet)
        db.commit()

        print("Admin account created successfully.")

    except Exception as error:
        db.rollback()
        print(f"Could not create admin: {error}")

    finally:
        db.close()


if __name__ == "__main__":
    main()