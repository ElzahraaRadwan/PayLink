from src.billerintegration.base import BaseBillerAdapter
from src.billerintegration.factory import BillerAdapterFactory
from src.billerintegration.schemas import (
    BillerCallbackPayload,
    BillerCode,
    BillInquiryRequest,
    BillInquiryResult,
    BillPaymentRequest,
    BillPaymentResult,
    PaymentStatus,
)
from src.billerintegration.service import BillerIntegrationService


class PassThroughTopUpAdapter(BaseBillerAdapter):
    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        raise NotImplementedError

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        raise NotImplementedError

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=payload.biller_code,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )


class FakeCallbackLedger:
    def __init__(self) -> None:
        self.status_by_tx: dict[str, PaymentStatus] = {}
        self.completions = 0
        self.logs: list[str] = []

    def record(self, result: BillPaymentResult) -> None:
        tx_ref = result.biller_tx_ref or result.idempotency_key
        if (
            self.status_by_tx.get(tx_ref) == PaymentStatus.SUCCESS
            and result.status == PaymentStatus.SUCCESS
        ):
            self.logs.append(f"IGNORED_DUPLICATE_CALLBACK:{tx_ref}")
            return

        self.status_by_tx[tx_ref] = result.status
        if result.status == PaymentStatus.SUCCESS:
            self.completions += 1


def test_topupnet_duplicate_success_callback_is_ignored_and_logged():
    factory = BillerAdapterFactory()
    factory.register(BillerCode.TOPUPNET, PassThroughTopUpAdapter())
    service = BillerIntegrationService(factory)

    ledger = FakeCallbackLedger()
    ledger.status_by_tx["TOPUP-900"] = PaymentStatus.PENDING

    payload = BillerCallbackPayload(
        biller_code=BillerCode.TOPUPNET,
        biller_tx_ref="TOPUP-900",
        idempotency_key="idem-topup-6",
        status=PaymentStatus.SUCCESS,
    )

    first = service.handle_callback(payload)
    ledger.record(first)

    second = service.handle_callback(payload)
    ledger.record(second)

    assert first.status == PaymentStatus.SUCCESS
    assert second.status == PaymentStatus.SUCCESS
    assert ledger.completions == 1
    assert ledger.logs == ["IGNORED_DUPLICATE_CALLBACK:TOPUP-900"]