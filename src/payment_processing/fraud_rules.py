"""Fraud checks as a Chain of Responsibility (FR-18, FR-19, FR-21).

Each rule checks one thing. If it passes, it hands over to the next rule. The first rule
that fails stops the chain and gives the clear reason shown to the customer.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from .config import PaymentConfig
from .money import egp
from .ports import VerificationLevel
from .repository import InMemoryBlockRepository, InMemoryPaymentRepository


@dataclass
class FraudContext:
    customer_id: str
    amount: Decimal  # total the wallet will be charged (bill amount + fee)
    level: VerificationLevel
    now: datetime
    config: PaymentConfig
    payments: InMemoryPaymentRepository
    blocks: InMemoryBlockRepository


@dataclass(frozen=True)
class FraudResult:
    passed: bool
    reason: Optional[str] = None


PASSED = FraudResult(True)


class FraudRule(ABC):
    def __init__(self) -> None:
        self._next: Optional[FraudRule] = None

    def set_next(self, rule: "FraudRule") -> "FraudRule":
        self._next = rule
        return rule

    def check(self, ctx: FraudContext) -> FraudResult:
        result = self.evaluate(ctx)
        if not result.passed:
            return result
        return self._next.check(ctx) if self._next else PASSED

    @abstractmethod
    def evaluate(self, ctx: FraudContext) -> FraudResult: ...


class BlockedAccountRule(FraudRule):
    def evaluate(self, ctx: FraudContext) -> FraudResult:
        block = ctx.blocks.active_block(ctx.customer_id, ctx.now)
        if block is None:
            return PASSED
        return FraudResult(False, "The account is blocked")


class SinglePaymentLimitRule(FraudRule):
    def evaluate(self, ctx: FraudContext) -> FraudResult:
        if ctx.amount < ctx.config.min_payment:
            return FraudResult(False, f"The payment is below the minimum of {egp(ctx.config.min_payment)}")
        if ctx.amount > ctx.config.max_payment:
            return FraudResult(False, f"The payment is above the maximum of {egp(ctx.config.max_payment)}")
        return PASSED


class DailyLimitRule(FraudRule):
    def evaluate(self, ctx: FraudContext) -> FraudResult:
        limit = (
            ctx.config.daily_limit_verified
            if ctx.level == VerificationLevel.VERIFIED
            else ctx.config.daily_limit_basic
        )
        already_today = ctx.payments.daily_total(ctx.customer_id, ctx.now.date())
        if already_today + ctx.amount > limit:
            return FraudResult(False, f"The payment exceeds the daily limit of {egp(limit)}")
        return PASSED


class VelocityRule(FraudRule):
    """More than 5 payments in 60 seconds blocks the account for 10 minutes.

    The payment being checked is already saved, so it counts as one of the payments in
    the window: the 6th payment inside 60 seconds is the one that trips the rule.
    """

    def evaluate(self, ctx: FraudContext) -> FraudResult:
        cfg = ctx.config
        since = ctx.now - timedelta(seconds=cfg.velocity_window_seconds)
        recent = ctx.payments.count_created_since(ctx.customer_id, since)
        if recent <= cfg.velocity_max_payments:
            return PASSED
        until = ctx.now + timedelta(seconds=cfg.block_duration_seconds)
        ctx.blocks.block(ctx.customer_id, "Too many payments in a short time", until)
        minutes = cfg.block_duration_seconds // 60
        return FraudResult(
            False,
            f"Too many payments in {cfg.velocity_window_seconds} seconds; "
            f"the account is blocked for {minutes} minutes",
        )


def build_default_chain() -> FraudRule:
    blocked = BlockedAccountRule()
    blocked.set_next(SinglePaymentLimitRule()).set_next(DailyLimitRule()).set_next(VelocityRule())
    return blocked
