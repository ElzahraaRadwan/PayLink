from fastapi import FastAPI

from src.payment_processing.account_blocks import AccountBlockService
from src.payment_processing.events import EventBus
from src.payment_processing.payment_service import PaymentService
from src.payment_processing.repository import (
    InMemoryAuditLog,
    InMemoryBlockRepository,
    InMemoryPaymentRepository,
)
from src.payment_processing.routes import create_router
from tests.fakes import FakeAccounts, FakeBiller, FakeFees, FakeWallet

app = FastAPI(title="PayLink API", version="1.0.0")

# Wire Payment Processing module (teammates can swap fakes for real repositories/adapters)
_log: list[str] = []
_payments_repo = InMemoryPaymentRepository()
_blocks_repo = InMemoryBlockRepository()
_audit_log = InMemoryAuditLog()
_event_bus = EventBus()

_payment_service = PaymentService(
    wallet=FakeWallet(_log),
    fees=FakeFees(),
    billers=FakeBiller(_log),
    accounts=FakeAccounts(),
    payments=_payments_repo,
    blocks=_blocks_repo,
    bus=_event_bus,
    audit=_audit_log,
)
_block_service = AccountBlockService(_blocks_repo, _audit_log)

app.include_router(create_router(_payment_service, _block_service))


@app.get("/")
def read_root():
    return {"status": "ok", "message": "PayLink Backend Service is Running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
