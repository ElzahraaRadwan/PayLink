from decimal import Decimal
import httpx
import pytest

from src.billerintegration.adapters.electroco_v1 import ElectroCoV1Adapter
from src.billerintegration.schemas import BillerCode, BillPaymentRequest, PaymentStatus


def test_electroco_timeout_returns_unknown_status() -> None:
    def slow_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("ElectroCo took 12s to respond", request=request)

    transport = httpx.MockTransport(slow_handler)
    client = httpx.Client(transport=transport)
    adapter = ElectroCoV1Adapter(base_url="http://electroco.local", client=client)

    result = adapter.pay_bill(
        BillPaymentRequest(
            biller_code=BillerCode.ELECTROCO_V1,
            subscriber_ref="MTR-12",
            bill_reference="BILL-12",
            amount=Decimal("300.00"),
            idempotency_key="idem-timeout-12s",
        )
    )

    assert result.status == PaymentStatus.UNKNOWN
    assert result.error_code == "BILLER_TIMEOUT"