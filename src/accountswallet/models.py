from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Numeric,
    String
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    full_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    phone: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False
    )

    hashed_password: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    role: Mapped[str] = mapped_column(
        String(30), nullable=False, default="customer"
    )

    verification_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="basic"
    )

    is_blocked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    wallet = relationship(
        "Wallet",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="EGP"
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user = relationship("User", back_populates="wallet")

    ledger_entries = relationship(
        "LedgerEntry",
        back_populates="wallet",
        cascade="all, delete-orphan"
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    wallet_id: Mapped[str] = mapped_column(
        ForeignKey("wallets.id"),
        nullable=False
    )

    payment_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    entry_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    wallet = relationship(
        "Wallet",
        back_populates="ledger_entries"
    )