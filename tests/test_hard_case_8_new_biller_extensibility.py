import inspect
from decimal import Decimal

from src.billerintegration import factory as factory_module
from src.billerintegration import service as service_module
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


class NetCoAdapter(BaseBillerAdapter):
    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        return BillInquiryResult(
            biller_code=BillerCode.NETCO,
            subscriber_ref=request.subscriber_ref,
            bill_found=True,
            bill_reference="NET-INV-8",
            amount_due=Decimal("150.00"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=BillerCode.NETCO,
            idempotency_key=request.idempotency_key,
            status=PaymentStatus.SUCCESS,
            biller_tx_ref="NET-TX-8",
        )

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=payload.biller_code,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
        )


def test_new_biller_registered_without_modifying_factory_or_service():
    factory_source_before = inspect.getsource(factory_module)
    service_source_before = inspect.getsource(service_module)

    factory = BillerAdapterFactory()
    factory.register(BillerCode.NETCO, NetCoAdapter())
    service = BillerIntegrationService(factory)

    req = BillPaymentRequest(
        biller_code=BillerCode.NETCO,
        subscriber_ref="NET-008",
        amount=Decimal("150.00"),
        idempotency_key="idem-netco-8",
    )

    result = service.pay_bill(req)

    assert BillerCode.NETCO in factory.supported_billers()
    assert result.status == PaymentStatus.SUCCESS
    assert result.biller_tx_ref == "NET-TX-8"
    assert inspect.getsource(factory_module) == factory_source_before
    assert inspect.getsource(service_module) == service_source_before