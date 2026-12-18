"""Fake versions of the teammates' modules so Payment Processing can be tested alone."""
from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Mapping, Optional

from src.notifications.notification_service import Channel, NotificationService
from src.payment_processing.account_blocks import AccountBlockService
from src.payment_processing.config import PaymentConfig
from src.payment_processing.events import EventBus
from src.payment_processing.payment_service import PaymentRequest, PaymentService
from src.payment_processing.ports import (
    BillerResult,
    BillerStatus,
    BillerTimeout,
    Contact,
    VerificationLevel,
)
from src.payment_processing.repository import (
    InMemoryAuditLog,
    InMemoryBlockRepository,
    InMemoryPaymentRepository,
)

START = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)


class FakeWallet:
    """Atomic hold, like the real Wallet module must be."""

    def __init__(self, log: List[str]) -> None:
        self.log = log
        self.available: Dict[str, Decimal] = defaultdict(Decimal)
        self.held: Dict[str, Decimal] = defaultdict(Decimal)
        self.fee_income = Decimal("0.00")
        self.commissions: List[tuple] = []
        self.calls: List[tuple] = []
        self.barrier: Optional[threading.Barrier] = None
        self._lock = threading.Lock()

    def hold_funds(self, customer_id: str, amount: Decimal, reference: str) -> bool:
        if self.barrier:
            self.barrier.wait(timeout=5)  # make two payments reach the wallet together
        with self._lock:
            self.calls.append(("hold", reference))
            self.log.append("wallet.hold")
            if self.available[customer_id] < amount:
                return False
            self.available[customer_id] -= amount
            self.held[customer_id] += amount
            return True

    def release_hold(self, customer_id: str, amount: Decimal, reference: str) -> None:
        with self._lock:
            self.calls.append(("release", reference))
            self.log.append("wallet.release")
            self.held[customer_id] -= amount
            self.available[customer_id] += amount

    def commit_hold(self, customer_id: str, amount: Decimal, reference: str, fee: Decimal) -> None:
        with self._lock:
            self.calls.append(("charge", reference))
            self.log.append("wallet.charge")
            self.held[customer_id] -= amount
            self.fee_income += fee

    def credit_commission(self, agent_id: str, amount: Decimal, reference: str) -> None:
        with self._lock:
            self.commissions.append((agent_id, amount, reference))
            self.available[agent_id] += amount

    def count(self, name: str) -> int:
        return sum(1 for call in self.calls if call[0] == name)


class FakeFees:
    def __init__(self) -> None:
        self.fee = Decimal("2.50")

    def calculate(self, biller_id, amount, on_date) -> Decimal:
        return self.fee

    def commission(self, fee: Decimal) -> Decimal:
        return fee * Decimal("0.40")


class FakeBiller:
    def __init__(self, log: List[str]) -> None:
        self.log = log
        self.behaviour = "confirm"  # confirm | refuse | accept
        self.refuse_reason = "Error code 17: bill not payable"
        self.delay_seconds = 0
        self.pay_calls = 0
        self.status_answers: List[object] = []  # BillerResult or BillerTimeout, used in order
        self.status_calls = 0

    def send_payment(
        self, biller_id, reference, amount, fields: Mapping[str, str], timeout_seconds
    ) -> BillerResult:
        self.pay_calls += 1
        self.log.append("biller.pay")
        if self.delay_seconds > timeout_seconds:
            raise BillerTimeout(f"no answer in {timeout_seconds}s")
        if self.behaviour == "refuse":
            return BillerResult(BillerStatus.REFUSED, self.refuse_reason)
        if self.behaviour == "accept":
            return BillerResult(BillerStatus.ACCEPTED)
        return BillerResult(BillerStatus.CONFIRMED)

    def query_status(self, biller_id, reference, timeout_seconds) -> BillerResult:
        self.status_calls += 1
        answer = self.status_answers.pop(0) if self.status_answers else BillerResult(BillerStatus.ACCEPTED)
        if isinstance(answer, BillerTimeout):
            raise answer
        return answer  # type: ignore[return-value]


class FakeAccounts:
    def __init__(self) -> None:
        self.levels: Dict[str, VerificationLevel] = {}
        self.contacts: Dict[str, Contact] = {}

    def verification_level(self, customer_id: str) -> VerificationLevel:
        return self.levels.get(customer_id, VerificationLevel.BASIC)

    def contact(self, customer_id: str) -> Contact:
        return self.contacts.get(customer_id, Contact("+201000000000", "device-1"))


@dataclass
class FakeProvider:
    """A notification provider that fails its first `fail_times` calls (use a big number = down)."""

    fail_times: int = 0
    sent: List[str] = field(default_factory=list)
    calls: int = 0

    def send(self, contact: Contact, message: str) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("provider down")
        self.sent.append(message)


class System:
    """Everything wired together for a test."""

    def __init__(self, config: Optional[PaymentConfig] = None) -> None:
        self.log: List[str] = []
        self.clock = FakeClock()
        self.wallet = FakeWallet(self.log)
        self.fees = FakeFees()
        self.biller = FakeBiller(self.log)
        self.accounts = FakeAccounts()
        self.payments = InMemoryPaymentRepository()
        self.blocks = InMemoryBlockRepository()
        self.audit = InMemoryAuditLog()
        self.bus = EventBus()
        self.config = config or PaymentConfig()
        self.service = PaymentService(
            wallet=self.wallet,
            fees=self.fees,
            billers=self.biller,
            accounts=self.accounts,
            payments=self.payments,
            blocks=self.blocks,
            bus=self.bus,
            audit=self.audit,
            config=lambda: self.config,
            clock=self.clock,
        )
        self.block_service = AccountBlockService(self.blocks, self.audit, self.clock)
        self.sms = FakeProvider()
        self.push = FakeProvider()
        self.notifications = NotificationService(
            self.accounts,
            {Channel.SMS: self.sms, Channel.PUSH: self.push},
            lambda: self.config,
            self.clock,
        )
        self.notifications.register(self.bus)
        self._counter = 0

    def fund(self, customer_id: str, amount: str) -> None:
        self.wallet.available[customer_id] = Decimal(amount)

    def request(self, amount: str = "100.00", customer: str = "cust-1", key: Optional[str] = None,
                agent: Optional[str] = None) -> PaymentRequest:
        self._counter += 1
        return PaymentRequest(
            idempotency_key=key or f"key-{self._counter}",
            customer_id=customer,
            biller_id="electroco",
            amount=Decimal(amount),
            biller_fields={"meter_number": "123456"},
            agent_id=agent,
        )

    def pay(self, amount: str = "100.00", customer: str = "cust-1", key: Optional[str] = None,
            agent: Optional[str] = None):
        return self.service.pay(self.request(amount, customer, key, agent))
