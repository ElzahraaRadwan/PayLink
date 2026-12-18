from .base import BaseBillerAdapter
from .factory import BillerAdapterFactory, UnsupportedBillerError
from .schemas import (
    BillerCallbackPayload,
    BillerCode,
    BillInquiryRequest,
    BillInquiryResult,
    BillPaymentRequest,
    BillPaymentResult,
    PaymentStatus,
)


class BillerIntegrationService:
    """Application service coordinating bill inquiries, payments, and async callbacks."""

    def __init__(self, factory: BillerAdapterFactory) -> None:
        self._factory = factory

    def _resolve_adapter(self, biller_code: BillerCode) -> BaseBillerAdapter:
        return self._factory.get_adapter(biller_code)

    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        try:
            adapter = self._resolve_adapter(request.biller_code)
        except UnsupportedBillerError as exc:
            return BillInquiryResult(
                biller_code=request.biller_code,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status=f"UNSUPPORTED_BILLER:{exc}",
            )
        return adapter.inquire_bill(request)

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        try:
            adapter = self._resolve_adapter(request.biller_code)
        except UnsupportedBillerError as exc:
            return BillPaymentResult(
                biller_code=request.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code="UNSUPPORTED_BILLER",
                error_message=str(exc),
            )
        return adapter.pay_bill(request)

    def handle_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        try:
            adapter = self._resolve_adapter(payload.biller_code)
            return adapter.parse_callback(payload)
        except UnsupportedBillerError:
            return BillPaymentResult(
                biller_code=payload.biller_code,
                idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
                status=payload.status,
                biller_tx_ref=payload.biller_tx_ref,
                error_code=payload.error_code,
                error_message=payload.error_message,
            )