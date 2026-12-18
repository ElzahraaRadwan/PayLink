"""FR-22 / FR-23: SMS and push on completion, failure and Unknown, with delayed retries.

NotificationService is an Observer of the payment events. A failing provider never reaches the
payment: errors are caught here and recorded on the notification.

Retries (decision A6): a failed message is retried after 1, 5 and 15 minutes (3 retries); if the
third retry fails it is marked undelivered. A worker or timer calls `run_due()` to send them.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable, Dict, List, Optional, Protocol, Tuple

from src.payment_processing.config import PaymentConfig
from src.payment_processing.events import EventBus, PaymentCompleted, PaymentFailed, PaymentUnknown
from src.payment_processing.ports import AccountsPort, Contact

from .templates import render

logger = logging.getLogger(__name__)


class Channel(str, Enum):
    SMS = "SMS"
    PUSH = "PUSH"


class NotificationStatus(str, Enum):
    PENDING = "pending"  # failed, waiting for its next retry
    SENT = "sent"
    UNDELIVERED = "undelivered"


class NotificationProvider(Protocol):
    def send(self, contact: Contact, message: str) -> None:
        """Raise any exception when the provider cannot deliver."""


@dataclass
class Notification:
    customer_id: str
    payment_reference: str
    channel: Channel
    message: str
    created_at: datetime
    status: NotificationStatus = NotificationStatus.PENDING
    attempts: int = 0
    last_error: Optional[str] = None
    next_retry_at: Optional[datetime] = None

    @property
    def retry_count(self) -> int:
        """Retries only (the first try is not a retry). Matches notifications.retry_count in the ER."""
        return max(self.attempts - 1, 0)


class NotificationService:
    def __init__(
        self,
        accounts: AccountsPort,
        providers: Dict[Channel, NotificationProvider],
        config: Callable[[], PaymentConfig] = PaymentConfig,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._accounts = accounts
        self._providers = providers
        self._config = config
        self._clock = clock
        self.records: List[Notification] = []
        self._waiting: List[Tuple[Notification, Contact]] = []
        self._lock = threading.Lock()

    def register(self, bus: EventBus) -> None:
        bus.subscribe(PaymentCompleted, self.on_payment_completed)
        bus.subscribe(PaymentFailed, self.on_payment_failed)
        bus.subscribe(PaymentUnknown, self.on_payment_unknown)

    def on_payment_completed(self, event: PaymentCompleted) -> None:
        message = render("payment_completed", reference=event.reference, amount=event.amount)
        self._notify(event.customer_id, event.reference, message)

    def on_payment_failed(self, event: PaymentFailed) -> None:
        message = render(
            "payment_failed", reference=event.reference, amount=event.amount, reason=event.reason
        )
        self._notify(event.customer_id, event.reference, message)

    def on_payment_unknown(self, event: PaymentUnknown) -> None:
        message = render("payment_processing", reference=event.reference, amount=event.amount)
        self._notify(event.customer_id, event.reference, message)

    def run_due(self) -> int:
        """Send every retry whose time has come. Returns how many were tried."""
        now = self._clock()
        with self._lock:
            due = [item for item in self._waiting if item[0].next_retry_at <= now]
            self._waiting = [item for item in self._waiting if item[0].next_retry_at > now]
        for notification, contact in due:
            self._attempt(notification, contact)
        return len(due)

    def _notify(self, customer_id: str, reference: str, message: str) -> None:
        contact = self._accounts.contact(customer_id)
        for channel in (Channel.SMS, Channel.PUSH):  # each channel is independent
            notification = Notification(customer_id, reference, channel, message, self._clock())
            self.records.append(notification)
            self._attempt(notification, contact)

    def _attempt(self, notification: Notification, contact: Contact) -> None:
        notification.attempts += 1
        try:
            self._providers[notification.channel].send(contact, notification.message)
        except Exception as error:  # provider down, timeout, bad response...
            notification.last_error = str(error)
            logger.warning(
                "%s attempt %d failed: %s", notification.channel.value, notification.attempts, error
            )
            delays = self._config().notification_retry_delays_seconds
            if notification.retry_count < len(delays):
                notification.status = NotificationStatus.PENDING
                wait = timedelta(seconds=delays[notification.retry_count])
                notification.next_retry_at = self._clock() + wait
                with self._lock:
                    self._waiting.append((notification, contact))
            else:
                notification.status = NotificationStatus.UNDELIVERED
                notification.next_retry_at = None
            return
        notification.status = NotificationStatus.SENT
        notification.last_error = None
        notification.next_retry_at = None
