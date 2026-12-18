from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class FeeType(str, Enum):
    FIXED = "fixed"
    PERCENTAGE = "percentage"


class FeeRule(BaseModel):
    biller_code: str = Field(..., min_length=1)
    fee_type: FeeType
    fixed_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    percentage: Decimal = Field(default=Decimal("0.00"), ge=0)
    min_fee: Decimal | None = Field(default=None, ge=0)
    max_fee: Decimal | None = Field(default=None, ge=0)
    commission_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = "EGP"


class FeeCalculationRequest(BaseModel):
    biller_code: str = Field(..., min_length=1)
    principal_amount: Decimal = Field(..., gt=0)
    currency: str = "EGP"


class FeeCalculationResult(BaseModel):
    biller_code: str
    principal_amount: Decimal
    fee_amount: Decimal
    commission_amount: Decimal
    total_amount: Decimal
    currency: str = "EGP"