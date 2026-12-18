"""In-memory repositories. Replace them with database-backed ones (see migrations/)."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional

from .payment import Payment, PaymentStatus

# Payments whose money is held or taken. Rejected and refunded payments do not count
# toward the daily limit because the customer's money is back.
COMMITTED = frozenset(
    {
        PaymentStatus.FUNDS_HELD,
        PaymentStatus.SENT_TO_BILLER,
        PaymentStatus.UNKNOWN,
        PaymentStatus.COMPLETED,
    }
)


class InMemoryPaymentRepository:
    def __init__(self) -> None:
        self._payments: Dict[str, Payment] = {}
        self._lock = threading.RLock()

    def save(self, payment: Payment) -> None:
        with self._lock:
            self._payments[payment.reference] = payment

    def get(self, reference: str) -> Optional[Payment]:
        with self._lock:
            return self._payments.get(reference)

    def count_created_since(self, customer_id: str, since: datetime) -> int:
        with self._lock:
            return sum(
                1
                for p in self._payments.values()
                if p.customer_id == customer_id and p.created_at >= since
            )

    def daily_total(self, customer_id: str, day: date) -> Decimal:
        with self._lock:
            return sum(
                (
                    p.total
                    for p in self._payments.values()
                    if p.customer_id == customer_id
                    and p.created_at.date() == day
                    and p.status in COMMITTED
                ),
                Decimal("0.00"),
            )


@dataclass(frozen=True)
class AccountBlock:
    customer_id: str
    reason: str
    blocked_until: Optional[datetime]  # None = blocked until support unblocks


class InMemoryBlockRepository:
    def __init__(self) -> None:
        self._blocks: Dict[str, AccountBlock] = {}
        self._lock = threading.Lock()

    def block(self, customer_id: str, reason: str, until: Optional[datetime]) -> None:
        with self._lock:
            self._blocks[customer_id] = AccountBlock(customer_id, reason, until)

    def unblock(self, customer_id: str) -> None:
        with self._lock:
            self._blocks.pop(customer_id, None)

    def active_block(self, customer_id: str, now: datetime) -> Optional[AccountBlock]:
        with self._lock:
            block = self._blocks.get(customer_id)
        if block is None:
            return None
        if block.blocked_until is not None and now >= block.blocked_until:
            return None  # the timed block has ended
        return block


@dataclass(frozen=True)
class AuditEntry:
    actor: str
    action: str
    target: str
    reason: str
    at: datetime


class InMemoryAuditLog:
    def __init__(self) -> None:
        self.entries: List[AuditEntry] = []

    def record(self, actor: str, action: str, target: str, reason: str, at: datetime) -> None:
        self.entries.append(AuditEntry(actor, action, target, reason, at))
