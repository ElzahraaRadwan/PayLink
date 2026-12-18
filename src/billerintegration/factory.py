from .base import BaseBillerAdapter
from .schemas import BillerCode


class UnsupportedBillerError(ValueError):
    """Raised when no adapter is registered for the requested biller code."""


class BillerAdapterFactory:
    """Factory that resolves and returns the concrete adapter for a given BillerCode."""

    def __init__(self, adapters: dict[BillerCode, BaseBillerAdapter] | None = None) -> None:
        self._adapters: dict[BillerCode, BaseBillerAdapter] = dict(adapters) if adapters else {}

    def register(self, biller_code: BillerCode, adapter: BaseBillerAdapter) -> None:
        self._adapters[biller_code] = adapter

    def unregister(self, biller_code: BillerCode) -> None:
        self._adapters.pop(biller_code, None)

    def get_adapter(self, biller_code: BillerCode) -> BaseBillerAdapter:
        adapter = self._adapters.get(biller_code)
        if adapter is None:
            raise UnsupportedBillerError(f"No adapter registered for biller: {biller_code}")
        return adapter

    def supported_billers(self) -> list[BillerCode]:
        return list(self._adapters.keys())