"""Events published by Payment Processing (Observer pattern).

Notifications subscribes to these. Later the bus can be replaced by a message broker
without touching the payment code.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable, DefaultDict, List, Type

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PaymentCompleted:
    reference: str
    customer_id: str
    amount: Decimal  # total charged: bill amount + fee


@dataclass(frozen=True)
class PaymentUnknown:
    reference: str
    customer_id: str
    amount: Decimal


@dataclass(frozen=True)
class PaymentFailed:
    reference: str
    customer_id: str
    amount: Decimal
    reason: str


class EventBus:
    def __init__(self) -> None:
        self._handlers: DefaultDict[Type, List[Callable]] = defaultdict(list)

    def subscribe(self, event_type: Type, handler: Callable) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: object) -> None:
        for handler in list(self._handlers[type(event)]):
            try:
                handler(event)
            except Exception:  # a broken subscriber must never break a payment
                logger.exception("Subscriber failed for %s", type(event).__name__)
