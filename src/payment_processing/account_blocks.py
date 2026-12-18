"""FR-21: a support employee can block and unblock an account. Every action is audited (FR-25)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from .ports import AuditLog
from .repository import InMemoryBlockRepository


class AccountBlockService:
    def __init__(
        self,
        blocks: InMemoryBlockRepository,
        audit: AuditLog,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._blocks = blocks
        self._audit = audit
        self._clock = clock

    def block(self, customer_id: str, actor: str, reason: str) -> None:
        self._blocks.block(customer_id, reason, until=None)  # stays blocked until unblocked
        self._audit.record(actor, "ACCOUNT_BLOCKED", customer_id, reason, self._clock())

    def unblock(self, customer_id: str, actor: str, reason: str) -> None:
        self._blocks.unblock(customer_id)
        self._audit.record(actor, "ACCOUNT_UNBLOCKED", customer_id, reason, self._clock())
