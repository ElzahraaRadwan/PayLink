from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import repository
from .models import User, Wallet
from .security import hash_password


def register_user(
    db: Session,
    full_name: str,
    phone: str,
    password: str
):
    existing_user = repository.get_user_by_phone(db, phone)

    if existing_user:
        raise ValueError("This phone number is already registered.")

    user = User(
        id=str(uuid4()),
        full_name=full_name,
        phone=phone,
        hashed_password=hash_password(password),
        role="customer",
        verification_level="basic",
        is_blocked=False
    )

    wallet = Wallet(
        id=str(uuid4()),
        user_id=user.id,
        currency="EGP"
    )

    try:
        return repository.create_user(db, user, wallet)

    except IntegrityError as exc:
        db.rollback()
        raise ValueError("This phone number is already registered.") from exc

    except Exception:
        db.rollback()
        raise


def get_account(db: Session, user_id: str):
    user = repository.get_user_by_id(db, user_id)

    if not user:
        raise ValueError("User not found.")

    return user


def upgrade_verification(db: Session, user_id: str):
    user = get_account(db, user_id)

    user.verification_level = "verified"

    db.commit()
    db.refresh(user)

    return user


def block_account(db: Session, user_id: str):
    user = get_account(db, user_id)

    user.is_blocked = True

    db.commit()
    db.refresh(user)

    return user


def unblock_account(db: Session, user_id: str):
    user = get_account(db, user_id)

    user.is_blocked = False

    db.commit()
    db.refresh(user)

    return user