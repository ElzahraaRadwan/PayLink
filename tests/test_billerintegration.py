from decimal import Decimal

import httpx
import pytest
from pydantic import ValidationError

from src.billerintegration.adapters.aquaco import AquaCoAdapter
from src.billerintegration.adapters.electroco_v1 import ElectroCoV1Adapter
from src.billerintegration.adapters.topupnet import TopUpNetAdapter
from src.billerintegration.factory import BillerAdapterFactory, UnsupportedBillerError
from src.billerintegration.schemas import (
    BillerCallbackPayload,
    BillerCode,
    BillInquiryRequest,
    BillPaymentRequest,
    PaymentStatus,
)
from src.billerintegration.service import BillerIntegrationService


def make_client(handler) -> httpx.Client:
    """Create a mock httpx.Client backed by a custom request handler."""
    transport = httpx.MockTransport(handler)
    return httpx.Client(transport=transport)


def test_schemas_decimal_and_validation() -> None:
    req = BillPaymentRequest(
        biller_code=BillerCode.ELECTROCO_V1,
        subscriber_ref="MTR-100",
        amount=Decimal("125.50"),
        idempotency_key="idem-001",
    )
    assert isinstance(req.amount, Decimal)
    assert req.amount == Decimal("125.50")

    with pytest.raises(ValidationError):
        BillPaymentRequest(
            biller_code=BillerCode.ELECTROCO_V1,
            subscriber_ref="MTR-100",
            amount=Decimal("0"),
            idempotency_key="idem-002",
        )


def test_electroco_v1_inquiry_and_payment_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/inquiry"):
            return httpx.Response(
                200,
                json={
                    "found": True,
                    "bill_id": "BILL-901",
                    "amount_egp": "250.75",
                    "due_date": "2026-12-25T00:00:00",
                    "status": "UNPAID",
                },
            )
        if request.url.path.endswith("/pay"):
            return httpx.Response(
                200,
                json={
                    "status": "paid",
                    "tx_ref": "ELC-TX-777",
                },
            )
        return httpx.Response(404)

    client = make_client(handler)
    adapter = ElectroCoV1Adapter(base_url="http://electroco.local", client=client)

    inquiry = adapter.inquire_bill(
        BillInquiryRequest(biller_code=BillerCode.ELECTROCO_V1, subscriber_ref="12345")
    )
    assert inquiry.bill_found is True
    assert inquiry.amount_due == Decimal("250.75")
    assert inquiry.bill_reference == "BILL-901"

    payment = adapter.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.ELECTROCO_V1,
            subscriber_ref="12345",
            bill_reference="BILL-901",
            amount=Decimal("250.75"),
            idempotency_key="idem-elc-1",
        )
    )
    assert payment.status == PaymentStatus.SUCCESS
    assert payment.biller_tx_ref == "ELC-TX-777"


def test_aquaco_soap_rejects_amount_exceeding_bill() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Content-Type") == "text/xml; charset=utf-8"
        soap_response = """<?xml version="1.0" encoding="utf-8"?>
        <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                       xmlns:aq="http://aquaco.example.com/billing">
            <soap:Body>
                <aq:PayBillResponse>
                    <aq:Status>REJECTED</aq:Status>
                    <aq:ErrorCode>AMOUNT_EXCEEDS_BILL</aq:ErrorCode>
                    <aq:ErrorMessage>Payment amount exceeds outstanding bill</aq:ErrorMessage>
                </aq:PayBillResponse>
            </soap:Body>
        </soap:Envelope>"""
        return httpx.Response(200, text=soap_response)

    client = make_client(handler)
    adapter = AquaCoAdapter(endpoint_url="http://aquaco.local/soap", client=client)

    result = adapter.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.AQUACO,
            subscriber_ref="ACC-55",
            bill_reference="WTR-10",
            amount=Decimal("999.00"),
            idempotency_key="idem-aq-1",
        )
    )
    assert result.status == PaymentStatus.FAILED
    assert result.error_code == "AMOUNT_EXCEEDS_BILL"


def test_topupnet_pending_and_callback_flow() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            202,
            json={
                "status": "accepted",
                "tx_ref": "TOP-REQ-42",
            },
        )

    client = make_client(handler)
    adapter = TopUpNetAdapter(
        base_url="http://topup.local",
        default_callback_url="http://paylink.local/callbacks/topupnet",
        client=client,
    )

    initial = adapter.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.TOPUPNET,
            subscriber_ref="01000000000",
            amount=Decimal("50.00"),
            idempotency_key="idem-top-1",
        )
    )
    assert initial.status == PaymentStatus.PENDING
    assert initial.biller_tx_ref == "TOP-REQ-42"

    callback = BillerCallbackPayload(
        biller_code=BillerCode.TOPUPNET,
        biller_tx_ref="TOP-REQ-42",
        idempotency_key="idem-top-1",
        status=PaymentStatus.SUCCESS,
    )
    final = adapter.parse_callback(callback)
    assert final.status == PaymentStatus.SUCCESS
    assert final.idempotency_key == "idem-top-1"


def test_factory_and_service_unsupported_biller() -> None:
    factory = BillerAdapterFactory()
    with pytest.raises(UnsupportedBillerError):
        factory.get_adapter(BillerCode.NETCO)

    service = BillerIntegrationService(factory=factory)
    result = service.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.NETCO,
            subscriber_ref="NET-1",
            amount=Decimal("100.00"),
            idempotency_key="idem-net-1",
        )
    )
    assert result.status == PaymentStatus.FAILED
    assert result.error_code == "UNSUPPORTED_BILLER"