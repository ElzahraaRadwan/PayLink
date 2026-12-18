from datetime import datetime
from decimal import Decimal, InvalidOperation
import xml.etree.ElementTree as ET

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


class AquaCoAdapter(BaseBillerAdapter):
    """Adapter for AquaCo (slower SOAP/XML biller; rejects payments exceeding bill amount)."""

    biller_code: BillerCode = BillerCode.AQUACO

    def __init__(
        self,
        endpoint_url: str,
        timeout_seconds: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def _build_soap_envelope(self, body_xml: str) -> str:
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" '
            'xmlns:aq="http://aquaco.example.com/billing">'
            f"<soap:Body>{body_xml}</soap:Body>"
            "</soap:Envelope>"
        )

    def _post_soap(self, soap_action: str, body_xml: str) -> str:
        envelope = self._build_soap_envelope(body_xml)
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": soap_action,
        }
        response = self._client.post(self.endpoint_url, content=envelope.encode("utf-8"), headers=headers)
        response.raise_for_status()
        return response.text

    def _find_text(self, root: ET.Element, tag_name: str) -> str | None:
        for elem in root.iter():
            local_name = elem.tag.split("}")[-1]
            if local_name == tag_name and elem.text is not None:
                text = elem.text.strip()
                return text if text else None
        return None

    def inquire_bill(self, request: BillInquiryRequest) -> BillInquiryResult:
        body_xml = (
            "<aq:InquireBillRequest>"
            f"<aq:AccountNumber>{request.subscriber_ref}</aq:AccountNumber>"
            "</aq:InquireBillRequest>"
        )

        try:
            xml_text = self._post_soap("http://aquaco.example.com/billing/InquireBill", body_xml)
            root = ET.fromstring(xml_text)
        except httpx.TimeoutException:
            return BillInquiryResult(
                biller_code=self.biller_code,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status="TIMEOUT",
            )
        except (httpx.HTTPError, ET.ParseError) as exc:
            return BillInquiryResult(
                biller_code=self.biller_code,
                subscriber_ref=request.subscriber_ref,
                bill_found=False,
                raw_status=f"ERROR:{exc.__class__.__name__}",
            )

        found_raw = (self._find_text(root, "BillFound") or "false").lower()
        bill_found = found_raw in {"true", "1", "yes"}

        amount_raw = self._find_text(root, "AmountDue")
        amount_due: Decimal | None = None
        if amount_raw is not None:
            try:
                amount_due = Decimal(amount_raw)
            except InvalidOperation:
                amount_due = None

        due_date_raw = self._find_text(root, "DueDate")
        due_date: datetime | None = None
        if due_date_raw:
            try:
                due_date = datetime.fromisoformat(due_date_raw)
            except ValueError:
                due_date = None

        return BillInquiryResult(
            biller_code=self.biller_code,
            subscriber_ref=request.subscriber_ref,
            bill_found=bill_found,
            bill_reference=self._find_text(root, "BillReference"),
            amount_due=amount_due,
            currency=self._find_text(root, "Currency") or "EGP",
            due_date=due_date,
            raw_status=self._find_text(root, "Status"),
        )

    def pay_bill(self, request: BillPaymentRequest) -> BillPaymentResult:
        body_xml = (
            "<aq:PayBillRequest>"
            f"<aq:AccountNumber>{request.subscriber_ref}</aq:AccountNumber>"
            f"<aq:BillReference>{request.bill_reference or ''}</aq:BillReference>"
            f"<aq:Amount>{request.amount}</aq:Amount>"
            f"<aq:IdempotencyKey>{request.idempotency_key}</aq:IdempotencyKey>"
            "</aq:PayBillRequest>"
        )

        try:
            xml_text = self._post_soap("http://aquaco.example.com/billing/PayBill", body_xml)
            root = ET.fromstring(xml_text)
        except httpx.TimeoutException:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code="BILLER_TIMEOUT",
                error_message="AquaCo SOAP request timed out",
            )
        except (httpx.HTTPError, ET.ParseError) as exc:
            return BillPaymentResult(
                biller_code=self.biller_code,
                idempotency_key=request.idempotency_key,
                status=PaymentStatus.FAILED,
                error_code="BILLER_SOAP_ERROR",
                error_message=str(exc),
            )

        status_raw = (self._find_text(root, "Status") or "").strip().lower()
        error_code = self._find_text(root, "ErrorCode")
        error_message = self._find_text(root, "ErrorMessage")
        tx_ref = self._find_text(root, "TransactionRef")

        is_success = status_raw in {"paid", "success", "approved"} and not error_code

        if is_success:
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
            error_code=error_code or "AQUACO_PAYMENT_REJECTED",
            error_message=error_message or "Payment rejected by AquaCo",
        )