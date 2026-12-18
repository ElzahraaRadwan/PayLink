"""Orchestration of one payment (section 2.2): checks, hold, biller call, result.

Order of work for one payment:
  create (Initiated) -> fraud checks -> hold funds (FundsHeld) -> call biller (SentToBiller)
  -> Completed | Failed -> Refunded | Unknown (re-queried later)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Callable, Mapping, Optional
from uuid import uuid4

from .config import PaymentConfig
from .events import EventBus, PaymentCompleted, PaymentFailed, PaymentUnknown
from .fraud_rules import FraudContext, FraudRule, build_default_chain
from .idempotency import IdempotencyStore
from .payment import Payment, PaymentStatus
from .ports import (
    AccountsPort,
    AuditLog,
    BillerGateway,
    BillerResult,
    BillerStatus,
    BillerTimeout,
    FeePort,
    WalletPort,
)
from .repository import InMemoryAuditLog, InMemoryBlockRepository, InMemoryPaymentRepository
from .retry import RetryScheduler

logger = logging.getLogger(__name__)


class PaymentNotFound(Exception):
    pass


@dataclass(frozen=True)
class PaymentRequest:
    idempotency_key: str
    customer_id: str
    biller_id: str
    amount: Decimal  # bill amount shown by the inquiry
    biller_fields: Mapping[str, str]
    agent_id: Optional[str] = None  # set when an agent pays on behalf of the customer


@dataclass(frozen=True)
class PaymentResult:
    reference: str
    status: PaymentStatus
    message: str


class PaymentService:
    def __init__(
        self,
        *,
        wallet: WalletPort,
        fees: FeePort,
        billers: BillerGateway,
        accounts: AccountsPort,
        payments: InMemoryPaymentRepository,
        blocks: InMemoryBlockRepository,
        bus: EventBus,
        config: Callable[[], PaymentConfig] = PaymentConfig,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        audit: Optional[AuditLog] = None,
        idempotency: Optional[IdempotencyStore] = None,
        fraud_chain: Optional[FraudRule] = None,
    ) -> None:
        self._wallet = wallet
        self._fees = fees
        self._billers = billers
        self._accounts = accounts
        self._payments = payments
        self._blocks = blocks
        self._bus = bus
        self._config = config
        self._clock = clock
        self._idempotency = idempotency or IdempotencyStore()
        self._audit = audit or InMemoryAuditLog()
        self._fraud_chain = fraud_chain or build_default_chain()
        self.retries = RetryScheduler(
            self._requery, self._wait_for_reconciliation, self._callback_timeout, clock, config
        )

    # ---- FR-9 / FR-10: pay a bill, once per idempotency key ------------------------------
    def pay(self, request: PaymentRequest) -> PaymentResult:
        return self._idempotency.execute(request.idempotency_key, lambda: self._process(request))

    def _process(self, request: PaymentRequest) -> PaymentResult:
        config = self._config()
        now = self._clock()
        fee = self._fees.calculate(request.biller_id, request.amount, now.date())
        payment = Payment(
            reference=f"PL-{uuid4().hex[:12].upper()}",
            customer_id=request.customer_id,
            biller_id=request.biller_id,
            amount=request.amount,
            fee=fee,
            created_at=now,
            agent_id=request.agent_id,
            biller_fields=request.biller_fields,
            idempotency_key=request.idempotency_key,
        )
        self._payments.save(payment)

        # Step 4 of section 2.2: fraud checks (limits, velocity, blocked account)
        verdict = self._fraud_chain.check(
            FraudContext(
                customer_id=payment.customer_id,
                amount=payment.total,
                level=self._accounts.verification_level(payment.customer_id),
                now=now,
                config=config,
                payments=self._payments,
                blocks=self._blocks,
            )
        )
        if not verdict.passed:
            return self._reject(payment, verdict.reason or "Rejected by fraud checks")

        # Step 5: hold the money before the biller is called (FR-12)
        if not self._wallet.hold_funds(payment.customer_id, payment.total, payment.reference):
            return self._reject(payment, "Insufficient balance")
        self._audit.record(
            payment.agent_id or payment.customer_id,
            "HOLD_FUNDS",
            payment.reference,
            f"Held {payment.total} EGP",
            self._clock(),
        )
        payment.funds_held(self._clock())
        payment.send_to_biller(self._clock())
        self._payments.save(payment)

        # Step 6: call the biller
        try:
            outcome = self._billers.send_payment(
                payment.biller_id,
                payment.reference,
                payment.amount,
                payment.biller_fields,
                config.biller_timeout_seconds,
            )
        except BillerTimeout:
            return self._time_out(payment)
        result = self._handle_outcome(payment, outcome)
        if outcome.status == BillerStatus.ACCEPTED:
            # Decision A1: no callback within the biller timeout -> the payment becomes Unknown
            self.retries.schedule_callback_deadline(payment.reference, config.biller_timeout_seconds)
        return result

    # ---- outcomes ------------------------------------------------------------------------
    def _reject(self, payment: Payment, reason: str) -> PaymentResult:
        payment.reject(reason, self._clock())
        self._payments.save(payment)
        self._audit.record(
            payment.agent_id or payment.customer_id,
            "PAYMENT_REJECTED",
            payment.reference,
            reason,
            self._clock(),
        )
        return PaymentResult(payment.reference, payment.status, f"Payment rejected: {reason}")

    def _time_out(self, payment: Payment, reason: Optional[str] = None) -> PaymentResult:
        # Money stays held. It is never refunded while the outcome is unknown.
        payment.time_out(self._clock(), reason or "No answer from the biller within the timeout")
        self._payments.save(payment)
        self.retries.schedule(payment.reference)
        self._bus.publish(PaymentUnknown(payment.reference, payment.customer_id, payment.total))  # A7
        return PaymentResult(
            payment.reference,
            payment.status,
            "Your payment is being processed. Your money stays held until the biller answers.",
        )

    def _handle_outcome(self, payment: Payment, outcome: BillerResult) -> PaymentResult:
        if outcome.status == BillerStatus.CONFIRMED:
            return self._complete(payment)
        if outcome.status == BillerStatus.REFUSED:
            return self._fail_and_refund(payment, outcome.reason or "The biller refused the payment")
        return PaymentResult(  # accepted: the biller will confirm later (e.g. TopUpNet callback)
            payment.reference,
            payment.status,
            "The biller accepted the payment and will confirm it shortly.",
        )

    def _complete(self, payment: Payment) -> PaymentResult:
        # Money first: if the wallet call fails the payment stays open and is retried later.
        self._wallet.commit_hold(payment.customer_id, payment.total, payment.reference, payment.fee)
        self._audit.record(
            payment.agent_id or payment.customer_id,
            "COMMIT_HOLD",
            payment.reference,
            f"Committed {payment.total} EGP",
            self._clock(),
        )
        if payment.agent_id:
            commission = self._fees.commission(payment.fee)
            self._wallet.credit_commission(payment.agent_id, commission, payment.reference)
            payment.commission_amount = commission
            self._audit.record(
                payment.agent_id,
                "AGENT_COMMISSION",
                payment.reference,
                f"Commission {commission} EGP",
                self._clock(),
            )
        payment.complete(self._clock())
        self._payments.save(payment)
        self._bus.publish(PaymentCompleted(payment.reference, payment.customer_id, payment.total))
        return PaymentResult(payment.reference, payment.status, "Payment completed.")

    def _fail_and_refund(self, payment: Payment, reason: str) -> PaymentResult:
        payment.fail(reason, self._clock())  # Failed: the hold is still in place
        self._wallet.release_hold(payment.customer_id, payment.total, payment.reference)
        self._audit.record(
            payment.agent_id or payment.customer_id,
            "RELEASE_HOLD",
            payment.reference,
            f"Refunded {payment.total} EGP: {reason}",
            self._clock(),
        )
        payment.refund(self._clock())  # Refunded: the hold went back to the wallet
        self._payments.save(payment)
        self._bus.publish(PaymentFailed(payment.reference, payment.customer_id, payment.total, reason))
        return PaymentResult(
            payment.reference,
            payment.status,
            f"Payment failed: {reason}. The held amount was returned to your wallet.",
        )

    # ---- late answers: callbacks, re-queries, reconciliation -----------------------------
    def apply_biller_result(self, reference: str, outcome: BillerResult) -> Payment:
        """Apply a biller answer that arrives after the first call.

        Used by TopUpNet callbacks (FR-14), by the re-query commands (FR-13) and by
        reconciliation. A payment that is already final ignores it, so a duplicate
        callback cannot complete a payment twice.
        """
        payment = self.find(reference)
        with payment.lock:
            if payment.status not in (PaymentStatus.SENT_TO_BILLER, PaymentStatus.UNKNOWN):
                logger.info("Ignoring late answer for %s in state %s", reference, payment.status.value)
                return payment
            self._handle_outcome(payment, outcome)
        return payment

    def _requery(self, reference: str) -> PaymentStatus:
        payment = self.find(reference)
        if payment.status != PaymentStatus.UNKNOWN:
            return payment.status
        try:
            outcome = self._billers.query_status(
                payment.biller_id, reference, self._config().biller_timeout_seconds
            )
        except BillerTimeout:
            return payment.status
        if outcome.status == BillerStatus.ACCEPTED:  # the biller still has no final answer
            return payment.status
        return self.apply_biller_result(reference, outcome).status

    def _callback_timeout(self, reference: str) -> None:
        """The biller accepted the payment but no callback came within the timeout (decision A1)."""
        payment = self.find(reference)
        with payment.lock:
            if payment.status != PaymentStatus.SENT_TO_BILLER:
                return  # the callback arrived in time
            self._time_out(payment, "No callback from the biller within the timeout")

    def _wait_for_reconciliation(self, reference: str) -> None:
        payment = self.find(reference)
        payment.awaiting_reconciliation = True
        self._payments.save(payment)

    # ---- FR-20: support search -----------------------------------------------------------
    def find(self, reference: str) -> Payment:
        payment = self._payments.get(reference)
        if payment is None:
            raise PaymentNotFound(reference)
        return payment
