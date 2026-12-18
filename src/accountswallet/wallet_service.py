from decimal import Decimal
from threading import Lock
from uuid import uuid4

from sqlalchemy.orm import Session

from . import repository
from .models import LedgerEntry

_WALLET_LOCKS: dict[str, Lock] = {}
_LOCKS_GUARD = Lock()

def _get_wallet_lock(wallet_id: str) -> Lock:
    with _LOCKS_GUARD:
        return _WALLET_LOCKS.setdefault(wallet_id, Lock())
    
def get_wallet(db: Session, user_id: str):
    wallet = repository.get_wallet_by_user_id(db, user_id)

    if not wallet:
        raise ValueError("Wallet not found.")

    return wallet


def calculate_balances(db: Session, wallet_id: str):
    entries = repository.get_wallet_entries(db, wallet_id)

    available_balance = Decimal("0.00")
    held_balance = Decimal("0.00")

    for entry in entries:
        amount = entry.amount

        if entry.entry_type in ("TOP_UP", "COMMISSION"):
            available_balance += amount

        elif entry.entry_type == "HOLD":
            available_balance -= amount
            held_balance += amount

        elif entry.entry_type == "RELEASE":
            available_balance += amount
            held_balance -= amount

        elif entry.entry_type == "CHARGE":
            held_balance -= amount

    return available_balance, held_balance


def get_wallet_balance(db: Session, user_id: str):
    wallet = get_wallet(db, user_id)

    available, held = calculate_balances(db, wallet.id)

    return {
        "wallet_id": wallet.id,
        "user_id": wallet.user_id,
        "currency": wallet.currency,
        "available_balance": available,
        "held_balance": held
    }


def top_up(db: Session, user_id: str, amount: Decimal):
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    wallet = get_wallet(db, user_id)

    entry = LedgerEntry(
        id=str(uuid4()),
        wallet_id=wallet.id,
        amount=amount,
        entry_type="TOP_UP"
    )

    return repository.add_ledger_entry(db, entry)


def hold_funds(
    db: Session,
    user_id: str,
    amount: Decimal,
    payment_id: str | None = None,
):
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    wallet = get_wallet(db, user_id)

    with _get_wallet_lock(wallet.id):
        db.expire_all()
        available, _ = calculate_balances(db, wallet.id)

        if available < amount:
            raise ValueError("Insufficient available balance.")

        entry = LedgerEntry(
            id=str(uuid4()),
            wallet_id=wallet.id,
            payment_id=payment_id,
            amount=amount,
            entry_type="HOLD",
        )

        return repository.add_ledger_entry(db, entry)


def release_hold(
    db: Session,
    user_id: str,
    amount: Decimal,
    payment_id: str | None = None
):
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    wallet = get_wallet(db, user_id)

    _, held = calculate_balances(db, wallet.id)

    if held < amount:
        raise ValueError("Insufficient held balance.")

    entry = LedgerEntry(
        id=str(uuid4()),
        wallet_id=wallet.id,
        payment_id=payment_id,
        amount=amount,
        entry_type="RELEASE"
    )

    return repository.add_ledger_entry(db, entry)


def commit_hold(
    db: Session,
    user_id: str,
    amount: Decimal,
    payment_id: str | None = None
):
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    wallet = get_wallet(db, user_id)

    _, held = calculate_balances(db, wallet.id)

    if held < amount:
        raise ValueError("Insufficient held balance.")

    entry = LedgerEntry(
        id=str(uuid4()),
        wallet_id=wallet.id,
        payment_id=payment_id,
        amount=amount,
        entry_type="CHARGE"
    )

    return repository.add_ledger_entry(db, entry)


def credit_commission(
    db: Session,
    agent_user_id: str,
    amount: Decimal,
    payment_id: str | None = None
):
    if amount <= 0:
        raise ValueError("Commission must be greater than zero.")

    wallet = get_wallet(db, agent_user_id)

    entry = LedgerEntry(
        id=str(uuid4()),
        wallet_id=wallet.id,
        payment_id=payment_id,
        amount=amount,
        entry_type="COMMISSION"
    )

    return repository.add_ledger_entry(db, entry)