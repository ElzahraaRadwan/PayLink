from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class BillerCategory(str, Enum):
    ELECTRICITY = "electricity"
    WATER = "water"
    MOBILE_TOPUP = "mobile_topup"
    INTERNET = "internet"


class BillerProfile(BaseModel):
    code: str = Field(..., min_length=1, description="كود الشركة الموحد")
    name: str = Field(..., min_length=1, description="اسم الشركة الظاهر")
    category: BillerCategory
    is_active: bool = True
    supports_inquiry: bool = True
    is_async: bool = False
    currency: str = "EGP"
    config: dict[str, Any] = Field(default_factory=dict)


class BillerCatalogResponse(BaseModel):
    billers: list[BillerProfile]