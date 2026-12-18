"""The Payment and its life cycle (section 2.5 of the brief) using the State pattern.

Every state is a class that knows which events it accepts. Anything else raises
InvalidTransition, so no transition outside the table can ever happen.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Mapping, Optional


class PaymentStatus(str, Enum):
    INITIATED = "Initiated"
    FUNDS_HELD = "FundsHeld"
    SENT_TO_BILLER = "SentToBiller"
    COMPLETED = "Completed"
    FAILED = "Failed"
    UNKNOWN = "Unknown"
    REJECTED = "Rejected"
    REFUNDED = "Refunded"


class InvalidTransition(Exception):
    """The event is not allowed by the life cycle in section 2.5."""


EVENTS = ("funds_held", "reject", "send_to_biller", "complete", "fail", "time_out", "refund")


class PaymentState:
    """Base state: every event is refused unless a concrete state overrides it."""

    status: PaymentStatus

    def _refuse(self, event: str) -> "PaymentState":
        raise InvalidTransition(
            f"Event '{event}' is not allowed while the payment is {self.status.value}"
        )

    def funds_held(self) -> "PaymentState":
        return self._refuse("funds_held")

    def reject(self) -> "PaymentState":
        return self._refuse("reject")

    def send_to_biller(self) -> "PaymentState":
        return self._refuse("send_to_biller")

    def complete(self) -> "PaymentState":
        return self._refuse("complete")

    def fail(self) -> "PaymentState":
        return self._refuse("fail")

    def time_out(self) -> "PaymentState":
        return self._refuse("time_out")

    def refund(self) -> "PaymentState":
        return self._refuse("refund")


class _Initiated(PaymentState):
    status = PaymentStatus.INITIATED

    def funds_held(self) -> PaymentState:  # fraud checks pass and the wallet has funds
        return FUNDS_HELD

    def reject(self) -> PaymentState:  # fraud check fails or funds are insufficient
        return REJECTED


class _FundsHeld(PaymentState):
    status = PaymentStatus.FUNDS_HELD

    def send_to_biller(self) -> PaymentState:
        return SENT_TO_BILLER


class _SentToBiller(PaymentState):
    status = PaymentStatus.SENT_TO_BILLER

    def complete(self) -> PaymentState:  # biller confirms
        return COMPLETED

    def fail(self) -> PaymentState:  # biller refuses
        return FAILED

    def time_out(self) -> PaymentState:  # no answer within the timeout
        return UNKNOWN


class _Unknown(PaymentState):
    status = PaymentStatus.UNKNOWN

    def complete(self) -> PaymentState:  # biller later confirms
        return COMPLETED

    def fail(self) -> PaymentState:  # biller later refuses, or reconciliation finds no payment
        return FAILED


class _Failed(PaymentState):
    status = PaymentStatus.FAILED

    def refund(self) -> PaymentState:  # hold released to the wallet
        return REFUNDED


class _Completed(PaymentState):
    status = PaymentStatus.COMPLETED  # final


class _Rejected(PaymentState):
    status = PaymentStatus.REJECTED  # final


class _Refunded(PaymentState):
    status = PaymentStatus.REFUNDED  # final


INITIATED = _Initiated()
FUNDS_HELD = _FundsHeld()
SENT_TO_BILLER = _SentToBiller()
UNKNOWN = _Unknown()
FAILED = _Failed()
COMPLETED = _Completed()
REJECTED = _Rejected()
REFUNDED = _Refunded()

FINAL_STATUSES = frozenset({PaymentStatus.COMPLETED, PaymentStatus.REJECTED, PaymentStatus.REFUNDED})


@dataclass(frozen=True)
class StatusChange:
    from_status: Optional[PaymentStatus]
    to_status: PaymentStatus
    reason: Optional[str]
    at: datetime


class Payment:
    def __init__(
        self,
        reference: str,
        customer_id: str,
        biller_id: str,
        amount: Decimal,
        fee: Decimal,
        created_at: datetime,
        agent_id: Optional[str] = None,
        biller_fields: Optional[Mapping[str, str]] = None,
        idempotency_key: Optional[str] = None,
    ) -> None:
        self.reference = reference
        self.customer_id = customer_id
        self.biller_id = biller_id
        self.amount = amount  # the bill amount
        self.fee = fee
        self.created_at = created_at
        self.agent_id = agent_id
        self.idempotency_key = idempotency_key
        self.commission_amount = Decimal("0.00")
        self.biller_fields: Dict[str, str] = dict(biller_fields or {})
        self.failure_reason: Optional[str] = None
        self.awaiting_reconciliation = False
        self.lock = threading.RLock()
        self._state: PaymentState = INITIATED
        self.history: List[StatusChange] = [
            StatusChange(None, PaymentStatus.INITIATED, "Payment created", created_at)
        ]

    @property
    def total(self) -> Decimal:
        return self.amount + self.fee

    @property
    def status(self) -> PaymentStatus:
        return self._state.status

    @property
    def is_final(self) -> bool:
        return self.status in FINAL_STATUSES

    def _apply(self, event: str, at: datetime, reason: Optional[str]) -> None:
        with self.lock:
            previous = self._state
            new_state = getattr(previous, event)()  # raises InvalidTransition, state untouched
            self._state = new_state
            self.history.append(StatusChange(previous.status, new_state.status, reason, at))

    def funds_held(self, at: datetime, reason: str = "Fraud checks passed and funds held") -> None:
        self._apply("funds_held", at, reason)

    def reject(self, reason: str, at: datetime) -> None:
        self._apply("reject", at, reason)
        self.failure_reason = reason

    def send_to_biller(self, at: datetime, reason: str = "Request sent to biller") -> None:
        self._apply("send_to_biller", at, reason)

    def complete(self, at: datetime, reason: str = "Biller confirmed") -> None:
        self._apply("complete", at, reason)

    def fail(self, reason: str, at: datetime) -> None:
        self._apply("fail", at, reason)
        self.failure_reason = reason

    def time_out(self, at: datetime, reason: str = "No answer from the biller within the timeout") -> None:
        self._apply("time_out", at, reason)

    def refund(self, at: datetime, reason: str = "Hold released to the wallet") -> None:
        self._apply("refund", at, reason)
