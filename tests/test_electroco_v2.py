from decimal import Decimal
import httpx

from src.billerintegration.adapters.electroco_v2 import ElectroCoV2Adapter
from src.billerintegration.factory import BillerAdapterFactory
from src.billerintegration.schemas import (
    BillerCode,
    BillInquiryRequest,
    BillPaymentRequest,
    PaymentStatus,
)
from src.billerintegration.service import BillerIntegrationService


def test_electroco_v2_inquiry_and_payment_success():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v2/bills/inquiry":
            return httpx.Response(
                200,
                json={
                    "bill_id": "ECV2-INV-10",
                    "amount_due": "410.50",
                    "currency": "EGP",
                    "status": "DUE",
                },
            )
        if request.url.path == "/v2/bills/pay":
            return httpx.Response(
                200,
                json={"status": "success", "transaction_ref": "ECV2-TX-99"},
            )
        return httpx.Response(404, json={"message": "Not found"})

    transport = httpx.MockTransport(handler)
    factory = BillerAdapterFactory()
    factory.register(BillerCode.ELECTROCO_V2, ElectroCoV2Adapter(transport=transport))
    service = BillerIntegrationService(factory)

    inq = service.inquire_bill(
        BillInquiryRequest(
            biller_code=BillerCode.ELECTROCO_V2,
            subscriber_ref="MTR-2002",
        )
    )
    assert inq.bill_found is True
    assert inq.bill_reference == "ECV2-INV-10"
    assert inq.amount_due == Decimal("410.50")

    pay = service.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.ELECTROCO_V2,
            subscriber_ref="MTR-2002",
            bill_reference="ECV2-INV-10",
            amount=Decimal("410.50"),
            idempotency_key="idem-ecv2-1",
        )
    )
    assert pay.status == PaymentStatus.SUCCESS
    assert pay.biller_tx_ref == "ECV2-TX-99"
    assert BillerCode.ELECTROCO_V2 in factory.supported_billers()


def test_electroco_v2_timeout_returns_unknown():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    transport = httpx.MockTransport(handler)
    factory = BillerAdapterFactory()
    factory.register(BillerCode.ELECTROCO_V2, ElectroCoV2Adapter(transport=transport))
    service = BillerIntegrationService(factory)

    pay = service.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.ELECTROCO_V2,
            subscriber_ref="MTR-2002",
            amount=Decimal("100.00"),
            idempotency_key="idem-ecv2-timeout",
        )
    )
    assert pay.status == PaymentStatus.UNKNOWN
    assert pay.error_code == "TIMEOUT"