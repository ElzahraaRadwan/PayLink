from decimal import Decimal
import httpx

from ..base import BaseBillerAdapter
from ..schemas import (
    BillerCallbackPayload,
    BillerCode,
    BillInquiryRequest,
    BillInquiryResult,
    BillPaymentRequest,
    BillPaymentResult,
    PaymentStatus,
)


class ElectroCoV2Adapter(BaseBillerAdapter):
    """Adapter for ElectroCo v2 REST API."""

    def __init__(
        self,
        base_url: str = "https://api.electroco.example/v2",
        timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
        )

    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        try:
            with self._client() as client:
                response = client.get(
                    "/bills/inquiry",
                    params={"meter_number": request.subscriber_ref},
                )
        except httpx.TimeoutException:
            return BillInquiryResult(
                biller_code=BillerCode.ELECTROCO_V2,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status="TIMEOUT",
            )

        if response.status_code == 404:
            return BillInquiryResult(
                biller_code=BillerCode.ELECTROCO_V2,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status="NOT_FOUND",
            )

        response.raise_for_status()
        data = response.json()
        return BillInquiryResult(
            biller_code=BillerCode.ELECTROCO_V2,
            subscriber_ref=request.subscriber_ref,
            bill_found=True,
            bill_reference=data.get("bill_id"),
            amount_due=Decimal(str(data["amount_due"])),
            currency=data.get("currency", "EGP"),
            raw_status=data.get("status", "DUE"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        payload = {
            "meter_number": request.subscriber_ref,
            "bill_id": request.bill_reference,
            "amount": str(request.amount),
            "currency": request.currency,
            "idempotency_key": request.idempotency_key,
        }
        try:
            with self._client() as client:
                response = client.post("/bills/pay", json=payload)
        except httpx.TimeoutException:
            return BillPaymentResult(
                biller_code=BillerCode.ELECTROCO_V2,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.UNKNOWN,
                error_code="TIMEOUT",
                error_message="ElectroCo v2 did not respond in time",
            )

        data = response.json()
        if response.status_code >= 400:
            return BillPaymentResult(
                biller_code=BillerCode.ELECTROCO_V2,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code=data.get("error_code", f"HTTP_{response.status_code}"),
                error_message=data.get("message", "ElectroCo v2 payment failed"),
            )

        raw_status = str(data.get("status", "success")).lower()
        status = (
            PaymentStatus.SUCCESS
            if raw_status == "success"
            else PaymentStatus.PENDING
            if raw_status == "pending"
            else PaymentStatus.FAILED
        )
        return BillPaymentResult(
            biller_code=BillerCode.ELECTROCO_V2,
            idempotency_key=request.idempotency_key,
            status=status,
            biller_tx_ref=data.get("transaction_ref"),
        )

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=BillerCode.ELECTROCO_V2,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )