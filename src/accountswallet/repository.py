from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import User, Wallet, LedgerEntry


def get_user_by_id(db: Session, user_id: str):
    return db.get(User, user_id)


def get_user_by_phone(db: Session, phone: str):
    statement = select(User).where(User.phone == phone)
    return db.scalar(statement)


def create_user(db: Session, user: User, wallet: Wallet):
    db.add(user)
    db.add(wallet)

    db.commit()

    db.refresh(user)
    db.refresh(wallet)

    return user


def get_wallet_by_user_id(db: Session, user_id: str):
    statement = select(Wallet).where(
        Wallet.user_id == user_id
    )

    return db.scalar(statement)


def add_ledger_entry(db: Session, entry: LedgerEntry):
    db.add(entry)
    db.commit()
    db.refresh(entry)

    return entry


def get_wallet_entries(db: Session, wallet_id: str):
    statement = (
        select(LedgerEntry)
        .where(LedgerEntry.wallet_id == wallet_id)
        .order_by(LedgerEntry.created_at.desc())
    )

    return list(db.scalars(statement).all())