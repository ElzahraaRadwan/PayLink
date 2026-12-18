"""FR-10: a repeated request with the same idempotency key returns the original result."""
from __future__ import annotations

import threading
from typing import Callable, Dict, TypeVar

T = TypeVar("T")


class IdempotencyStore:
    """Runs the work for a key once. Later (or concurrent) calls get the first result."""

    def __init__(self) -> None:
        self._results: Dict[str, object] = {}
        self._key_locks: Dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def execute(self, key: str, work: Callable[[], T]) -> T:
        with self._guard:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:  # a concurrent duplicate waits here, then reads the stored result
            if key in self._results:
                return self._results[key]  # type: ignore[return-value]
            result = work()  # if work raises, nothing is stored and the key can be retried
            self._results[key] = result
            return result
