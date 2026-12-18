from abc import ABC, abstractmethod

from .schemas import (
    BillerCallbackPayload,
    BillerCode,
    BillInquiryRequest,
    BillInquiryResult,
    BillPaymentRequest,
    BillPaymentResult,
)


class BaseBillerAdapter(ABC):
    """Abstract base contract for all external biller integration adapters."""

    biller_code: BillerCode

    @abstractmethod
    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        """Query the biller for an outstanding bill and return a normalized result."""
        raise NotImplementedError

    @abstractmethod
    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        """Submit a bill payment to the biller and return a normalized result."""
        raise NotImplementedError

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        """Convert an incoming asynchronous biller callback into a payment result."""
        return BillPaymentResult(
            biller_code=payload.biller_code,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )