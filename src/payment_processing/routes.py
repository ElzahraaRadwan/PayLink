"""REST endpoints of Payment Processing (documented automatically by OpenAPI in FastAPI).

POST /payments                          pay a bill (Idempotency-Key header is required)
GET  /payments/{reference}              support: one payment with its full history
POST /accounts/{customer_id}/block      support: block an account
POST /accounts/{customer_id}/unblock    support: unblock an account
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from .account_blocks import AccountBlockService
from .payment_service import PaymentNotFound, PaymentRequest, PaymentService


class PaymentIn(BaseModel):
    customer_id: str
    biller_id: str
    amount: Decimal
    biller_fields: Dict[str, str] = {}
    agent_id: Optional[str] = None


class PaymentOut(BaseModel):
    reference: str
    status: str
    message: str


class HistoryItem(BaseModel):
    from_status: Optional[str]
    to_status: str
    reason: Optional[str]
    at: datetime


class PaymentDetail(BaseModel):
    reference: str
    customer_id: str
    biller_id: str
    amount: Decimal
    fee: Decimal
    total: Decimal
    status: str
    failure_reason: Optional[str]
    awaiting_reconciliation: bool
    history: List[HistoryItem]


class BlockIn(BaseModel):
    actor: str  # the support employee (later taken from the login token)
    reason: str


def create_router(service: PaymentService, block_service: AccountBlockService) -> APIRouter:
    router = APIRouter()

    @router.post("/payments", response_model=PaymentOut, tags=["payments"])
    def create_payment(body: PaymentIn, idempotency_key: str = Header(..., alias="Idempotency-Key")):
        result = service.pay(
            PaymentRequest(
                idempotency_key=idempotency_key,
                customer_id=body.customer_id,
                biller_id=body.biller_id,
                amount=body.amount,
                biller_fields=body.biller_fields,
                agent_id=body.agent_id,
            )
        )
        return PaymentOut(reference=result.reference, status=result.status.value, message=result.message)

    @router.get("/payments/{reference}", response_model=PaymentDetail, tags=["support"])
    def get_payment(reference: str):
        try:
            p = service.find(reference)
        except PaymentNotFound:
            raise HTTPException(status_code=404, detail="Payment not found") from None
        return PaymentDetail(
            reference=p.reference,
            customer_id=p.customer_id,
            biller_id=p.biller_id,
            amount=p.amount,
            fee=p.fee,
            total=p.total,
            status=p.status.value,
            failure_reason=p.failure_reason,
            awaiting_reconciliation=p.awaiting_reconciliation,
            history=[
                HistoryItem(
                    from_status=h.from_status.value if h.from_status else None,
                    to_status=h.to_status.value,
                    reason=h.reason,
                    at=h.at,
                )
                for h in p.history
            ],
        )

    @router.post("/accounts/{customer_id}/block", status_code=204, tags=["support"])
    def block_account(customer_id: str, body: BlockIn):
        block_service.block(customer_id, body.actor, body.reason)

    @router.post("/accounts/{customer_id}/unblock", status_code=204, tags=["support"])
    def unblock_account(customer_id: str, body: BlockIn):
        block_service.unblock(customer_id, body.actor, body.reason)

    return router
