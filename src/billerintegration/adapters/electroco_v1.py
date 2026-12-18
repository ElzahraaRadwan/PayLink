from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from ..base import BaseBillerAdapter
from ..schemas import (
    BillerCode,
    BillInquiryRequest,
    BillInquiryResult,
    BillPaymentRequest,
    BillPaymentResult,
    PaymentStatus,
)


class ElectroCoV1Adapter(BaseBillerAdapter):
    """Adapter for ElectroCo v1 (synchronous REST/JSON biller)."""

    biller_code: BillerCode = BillerCode.ELECTROCO_V1

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 5.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        url = f"{self.base_url}/api/v1/bills/inquiry"
        payload = {"meter_number": request.subscriber_ref}

        try:
            response = self._client.post(url, json=payload)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except httpx.TimeoutException as exc:
            return BillInquiryResult(
                biller_code=self.biller_code,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status="TIMEOUT",
            )
        except httpx.HTTPError as exc:
            return BillInquiryResult(
                biller_code=self.biller_code,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status=f"HTTP_ERROR:{exc.__class__.__name__}",
            )

        bill_found = bool(data.get("found", False))
        amount_raw = data.get("amount_egp")
        amount_due = Decimal(str(amount_raw)) if amount_raw is not None else None
        due_date_raw = data.get("due_date")
        due_date = datetime.fromisoformat(due_date_raw) if due_date_raw else None

        return BillInquiryResult(
            biller_code=self.biller_code,
            subscriber_ref=request.subscriber_ref,
            bill_found=bill_found,
            bill_reference=data.get("bill_id"),
            amount_due=amount_due,
            currency="EGP",
            due_date=due_date,
            raw_status=data.get("status"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        url = f"{self.base_url}/api/v1/bills/pay"
        payload = {
            "meter_number": request.subscriber_ref,
            "bill_id": request.bill_reference,
            "amount_egp": str(request.amount),
            "idempotency_key": request.idempotency_key,
        }

        try:
            response = self._client.post(url, json=payload)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except httpx.TimeoutException:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.UNKNOWN,
                error_code="BILLER_TIMEOUT",
                error_message="ElectroCo v1 payment request timed out; status unknown",
            )
        except httpx.HTTPError as exc:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code="BILLER_HTTP_ERROR",
                error_message=str(exc),
            )

        raw_status = str(data.get("status", "")).lower()
        is_success = raw_status in {"paid", "success", "ok"}

        return BillPaymentResult(
            biller_code=self.biller_code,
            idempotency_key=request.idempotency_key,
            status=PaymentStatus.SUCCESS if is_success else PaymentStatus.FAILED,
            biller_tx_ref=data.get("tx_ref") or data.get("transaction_id"),
            error_code=None if is_success else (data.get("error_code") or "BILLER_REJECTED"),
            error_message=None if is_success else (data.get("message") or "Payment rejected by ElectroCo v1"),
        )