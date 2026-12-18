from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=150)
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    phone: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    phone: str
    role: str
    verification_level: str
    is_blocked: bool
    created_at: datetime


class TopUpRequest(BaseModel):
    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )


class WalletBalanceResponse(BaseModel):
    wallet_id: str
    user_id: str
    currency: str
    available_balance: Decimal
    held_balance: Decimal


class LedgerEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    wallet_id: str
    payment_id: str | None
    amount: Decimal
    entry_type: str
    created_at: datetime


class MessageResponse(BaseModel):
    message: str