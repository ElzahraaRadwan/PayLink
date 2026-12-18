"""Re-query of Unknown payments after 1, 5 and 15 minutes (FR-13), using the Command pattern.

Each re-query is a small command object that is scheduled for a time and executed later.
The scheduler also keeps the callback deadline of asynchronous billers (TopUpNet): if the
callback does not arrive within the biller timeout, the payment becomes Unknown (decision A1).
"""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, List, Set, Tuple

from .config import PaymentConfig
from .payment import PaymentStatus


class Command(ABC):
    @abstractmethod
    def execute(self) -> PaymentStatus: ...


@dataclass
class QueryBillerCommand(Command):
    reference: str
    requery: Callable[[str], PaymentStatus]

    def execute(self) -> PaymentStatus:
        return self.requery(self.reference)


@dataclass
class _Scheduled:
    due: datetime
    attempt: int
    total: int
    command: QueryBillerCommand


class RetryScheduler:
    def __init__(
        self,
        requery: Callable[[str], PaymentStatus],
        on_exhausted: Callable[[str], None],
        on_callback_timeout: Callable[[str], None],
        clock: Callable[[], datetime],
        config: Callable[[], PaymentConfig],
    ) -> None:
        self._requery = requery
        self._on_exhausted = on_exhausted
        self._on_callback_timeout = on_callback_timeout
        self._clock = clock
        self._config = config
        self._pending: List[_Scheduled] = []
        self._deadlines: List[Tuple[datetime, str]] = []
        self._lock = threading.Lock()

    def schedule(self, reference: str) -> None:
        delays = self._config().retry_delays_seconds
        start = self._clock()
        command = QueryBillerCommand(reference, self._requery)
        with self._lock:
            for attempt, delay in enumerate(delays, start=1):
                self._pending.append(
                    _Scheduled(start + timedelta(seconds=delay), attempt, len(delays), command)
                )

    def schedule_callback_deadline(self, reference: str, seconds: int) -> None:
        with self._lock:
            self._deadlines.append((self._clock() + timedelta(seconds=seconds), reference))

    def run_due(self) -> List[Tuple[str, int, PaymentStatus]]:
        """Run every command whose time has come. Called by a timer or a worker."""
        now = self._clock()
        with self._lock:
            due_deadlines = [d for d in self._deadlines if d[0] <= now]
            self._deadlines = [d for d in self._deadlines if d[0] > now]
        for _, reference in sorted(due_deadlines):
            self._on_callback_timeout(reference)  # may schedule the re-queries below
        with self._lock:
            due = sorted((s for s in self._pending if s.due <= now), key=lambda s: (s.due, s.attempt))
            self._pending = [s for s in self._pending if s.due > now]
        results: List[Tuple[str, int, PaymentStatus]] = []
        resolved: Set[str] = set()
        for item in due:
            reference = item.command.reference
            if reference in resolved:
                continue
            status = item.command.execute()
            results.append((reference, item.attempt, status))
            if status != PaymentStatus.UNKNOWN:
                resolved.add(reference)
                with self._lock:  # no need to ask again
                    self._pending = [s for s in self._pending if s.command.reference != reference]
            elif item.attempt == item.total:
                self._on_exhausted(reference)  # now it waits for reconciliation
        return results
