from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class BillerCode(str, Enum):
    ELECTROCO_V1 = "electroco_v1"
    ELECTROCO_V2 = "electroco_v2"
    AQUACO = "aquaco"
    TOPUPNET = "topupnet"
    NETCO = "netco"


class PaymentStatus(str, Enum):
    SUCCESS = "success"
    PENDING = "pending"   
    FAILED = "failed"     
    UNKNOWN = "unknown"

class BillInquiryRequest(BaseModel):
    biller_code: BillerCode
    subscriber_ref: str = Field(..., min_length=1, description="Meter, account, or mobile number")
    metadata: dict[str, Any] = Field(default_factory=dict)


class BillInquiryResult(BaseModel):
    biller_code: BillerCode
    subscriber_ref: str
    bill_found: bool
    bill_reference: str | None = None
    amount_due: Decimal | None = Field(default=None, ge=0)
    currency: str = "EGP"
    due_date: datetime | None = None
    raw_status: str | None = None


class BillPaymentRequest(BaseModel):
    biller_code: BillerCode
    subscriber_ref: str = Field(..., min_length=1)
    bill_reference: str | None = None
    amount: Decimal = Field(..., gt=0, description="The amount in the system's standard unit (e.g., EGP)")
    currency: str = "EGP"
    idempotency_key: str = Field(
        ...,
        min_length=1,
        description="A unique identifier to prevent duplicate payments",
    )
    callback_url: str | None = Field(default=None, description="Required for asynchronous operations")
    metadata: dict[str, Any] = Field(default_factory=dict)


class BillPaymentResult(BaseModel):
    biller_code: BillerCode
    idempotency_key: str
    status: PaymentStatus
    biller_tx_ref: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    processed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BillerCallbackPayload(BaseModel):
    biller_code: BillerCode
    biller_tx_ref: str = Field(..., min_length=1)
    idempotency_key: str | None = None
    status: PaymentStatus
    error_code: str | None = None
    error_message: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)