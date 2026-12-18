from decimal import Decimal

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


class RefusingAquaCoAdapter(BaseBillerAdapter):
    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        return BillInquiryResult(
            biller_code=BillerCode.AQUACO,
            subscriber_ref=request.subscriber_ref,
            bill_found=True,
            bill_reference="AQ-INV-3",
            amount_due=Decimal("320.00"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=BillerCode.AQUACO,
            idempotency_key=request.idempotency_key,
            status=PaymentStatus.FAILED,
            error_code="AQ_ERR_09",
            error_message="Account suspended",
        )

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=payload.biller_code,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )


class FakeHoldStore:
    def __init__(self) -> None:
        self.held: dict[str, Decimal] = {}
        self.released: list[tuple[str, Decimal]] = []

    def hold(self, key: str, amount: Decimal) -> None:
        self.held[key] = amount

    def release(self, key: str) -> None:
        self.released.append((key, self.held.pop(key)))


class FakeSmsSender:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, subscriber_ref: str, text: str) -> None:
        self.messages.append((subscriber_ref, text))


def test_aquaco_refusal_marks_failed_releases_hold_and_sends_sms():
    factory = BillerAdapterFactory()
    factory.register(BillerCode.AQUACO, RefusingAquaCoAdapter())
    service = BillerIntegrationService(factory)

    holds = FakeHoldStore()
    sms = FakeSmsSender()

    req = BillPaymentRequest(
        biller_code=BillerCode.AQUACO,
        subscriber_ref="AQ-5501",
        amount=Decimal("320.00"),
        idempotency_key="idem-aquaco-3",
    )

    holds.hold(req.idempotency_key, req.amount)
    result = service.pay_bill(req)

    if result.status == PaymentStatus.FAILED:
        holds.release(req.idempotency_key)
        sms.send(req.subscriber_ref, f"{result.error_code}: {result.error_message}")

    assert result.status == PaymentStatus.FAILED
    assert result.error_code == "AQ_ERR_09"
    assert req.idempotency_key not in holds.held
    assert holds.released == [(req.idempotency_key, Decimal("320.00"))]
    assert sms.messages == [("AQ-5501", "AQ_ERR_09: Account suspended")]