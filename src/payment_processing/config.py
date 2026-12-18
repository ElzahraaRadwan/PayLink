"""Business rules from section 2.6 of the brief. They live in configuration, not in code.

The service reads the configuration through a callable on every payment, so a changed
value (FR-24) applies to the next payment without a redeploy.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Tuple

_DECIMAL_KEYS = {"min_payment", "max_payment", "daily_limit_basic", "daily_limit_verified"}


@dataclass(frozen=True)
class PaymentConfig:
    min_payment: Decimal = Decimal("5.00")
    max_payment: Decimal = Decimal("10000.00")
    daily_limit_basic: Decimal = Decimal("5000.00")
    daily_limit_verified: Decimal = Decimal("30000.00")
    velocity_max_payments: int = 5
    velocity_window_seconds: int = 60
    block_duration_seconds: int = 600
    biller_timeout_seconds: int = 10
    # Re-query a payment in Unknown after 1, 5 and 15 minutes (counted from the timeout).
    retry_delays_seconds: Tuple[int, ...] = (60, 300, 900)
    # An SMS/push that fails is retried 3 times (after 1, 5 and 15 minutes), then marked undelivered.
    notification_retry_delays_seconds: Tuple[int, ...] = (60, 300, 900)

    @classmethod
    def from_json(cls, path: str | Path) -> "PaymentConfig":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        values: dict = {}
        for key, value in raw.items():
            if key in _DECIMAL_KEYS:
                values[key] = Decimal(str(value))  # JSON holds money as text, never as float
            elif key in ("retry_delays_seconds", "notification_retry_delays_seconds"):
                values[key] = tuple(int(v) for v in value)
            else:
                values[key] = int(value)
        return cls(**values)
