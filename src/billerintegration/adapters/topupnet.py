from decimal import Decimal
from typing import Any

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


class TopUpNetAdapter(BaseBillerAdapter):
    """Adapter for TopUpNet (asynchronous mobile top-up biller using accepted + callback)."""

    biller_code: BillerCode = BillerCode.TOPUPNET

    def __init__(
        self,
        base_url: str,
        default_callback_url: str | None = None,
        timeout_seconds: float = 5.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.default_callback_url = default_callback_url
        self.timeout_seconds = timeout_seconds
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        url = f"{self.base_url}/api/v1/topup/check"
        payload = {"msisdn": request.subscriber_ref}

        try:
            response = self._client.post(url, json=payload)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except httpx.TimeoutException:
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

        eligible = bool(data.get("eligible", True))
        min_amount_raw = data.get("min_amount")
        amount_due = Decimal(str(min_amount_raw)) if min_amount_raw is not None else None

        return BillInquiryResult(
            biller_code=self.biller_code,
            subscriber_ref=request.subscriber_ref,
            bill_found=eligible,
            bill_reference=data.get("offer_code"),
            amount_due=amount_due,
            currency="EGP",
            due_date=None,
            raw_status=data.get("status"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        callback_url = request.callback_url or self.default_callback_url
        url = f"{self.base_url}/api/v1/topup/charge"
        payload: dict[str, Any] = {
            "msisdn": request.subscriber_ref,
            "amount_egp": str(request.amount),
            "idempotency_key": request.idempotency_key,
        }
        if callback_url:
            payload["callback_url"] = callback_url

        try:
            response = self._client.post(url, json=payload)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except httpx.TimeoutException:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code="BILLER_TIMEOUT",
                error_message="TopUpNet charge request timed out",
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
        tx_ref = data.get("tx_ref") or data.get("request_id")

        if raw_status in {"accepted", "pending", "processing"}:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.PENDING,
                biller_tx_ref=tx_ref,
                error_code=None,
                error_message=None,
            )

        if raw_status in {"completed", "success", "paid"}:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.SUCCESS,
                biller_tx_ref=tx_ref,
                error_code=None,
                error_message=None,
            )

        return BillPaymentResult(
            biller_code=self.biller_code,
            idempotency_key=request.idempotency_key,
            status=PaymentStatus.FAILED,
            biller_tx_ref=tx_ref,
            error_code=data.get("error_code") or "TOPUP_REJECTED",
            error_message=data.get("message") or "TopUpNet rejected the charge request",
        )

    def parse_callback(self, payload: BillerCallbackPayload) -> BillPaymentResult:
        return BillPaymentResult(
            biller_code=self.biller_code,
            idempotency_key=payload.idempotency_key or payload.biller_tx_ref,
            status=payload.status,
            biller_tx_ref=payload.biller_tx_ref,
            error_code=payload.error_code,
            error_message=payload.error_message,
        )