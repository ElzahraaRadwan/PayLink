"""Interfaces to the modules owned by teammates.

Payment Processing only depends on these protocols, so the Wallet, Fees, Biller Integration
and Accounts modules can be plugged in without changing anything here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Mapping, Optional, Protocol


class VerificationLevel(str, Enum):
    BASIC = "Basic"
    VERIFIED = "Verified"


class BillerStatus(str, Enum):
    CONFIRMED = "confirmed"
    REFUSED = "refused"
    ACCEPTED = "accepted"  # biller took the request but has not decided yet (e.g. TopUpNet)


@dataclass(frozen=True)
class BillerResult:
    status: BillerStatus
    reason: Optional[str] = None


class BillerTimeout(Exception):
    """The biller did not answer within the timeout."""


@dataclass(frozen=True)
class Contact:
    phone: str
    device_token: Optional[str] = None


class WalletPort(Protocol):
    def hold_funds(self, customer_id: str, amount: Decimal, reference: str) -> bool:
        """Move amount from availableBalance to heldBalance. False if the balance is not enough.

        Must be atomic: two payments at the same moment can never take the balance below zero.
        """

    def release_hold(self, customer_id: str, amount: Decimal, reference: str) -> None:
        """Return a held amount to availableBalance."""

    def commit_hold(self, customer_id: str, amount: Decimal, reference: str, fee: Decimal) -> None:
        """Turn the hold into a final charge and credit PayLink's fee income."""

    def credit_commission(self, agent_id: str, amount: Decimal, reference: str) -> None:
        """Credit an agent's wallet."""


class FeePort(Protocol):
    def calculate(self, biller_id: str, amount: Decimal, on_date: date) -> Decimal: ...

    def commission(self, fee: Decimal) -> Decimal: ...


class BillerGateway(Protocol):
    def send_payment(
        self,
        biller_id: str,
        reference: str,
        amount: Decimal,
        fields: Mapping[str, str],
        timeout_seconds: int,
    ) -> BillerResult:
        """Raise BillerTimeout when the biller does not answer in time."""

    def query_status(self, biller_id: str, reference: str, timeout_seconds: int) -> BillerResult: ...


class AccountsPort(Protocol):
    def verification_level(self, customer_id: str) -> VerificationLevel: ...

    def contact(self, customer_id: str) -> Contact: ...


class AuditLog(Protocol):
    def record(self, actor: str, action: str, target: str, reason: str, at: datetime) -> None: ...
