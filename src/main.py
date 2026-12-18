from decimal import Decimal

from fastapi import FastAPI

from src.payment_processing.account_blocks import AccountBlockService
from src.payment_processing.events import EventBus
from src.payment_processing.payment_service import PaymentService
from src.payment_processing.ports import BillerResult, BillerStatus
from src.payment_processing.repository import (
    InMemoryAuditLog,
    InMemoryBlockRepository,
    InMemoryPaymentRepository,
)
from src.payment_processing.routes import create_router
from tests.fakes import FakeAccounts, FakeBiller, FakeFees, FakeWallet

app = FastAPI(title="PayLink API", version="1.0.0")

class DemoBiller(FakeBiller):
    def send_payment(self, biller_id, reference, amount, fields, timeout_seconds):
        if biller_id.lower() == "aquaco":
            return BillerResult(BillerStatus.REFUSED, "AquaCo: amount does not match bill")
        return super().send_payment(biller_id, reference, amount, fields, timeout_seconds)

_log: list[str] = []
_wallet = FakeWallet(_log)
_wallet.available["cust-1"] = Decimal("5000.00")

_payments_repo = InMemoryPaymentRepository()
_blocks_repo = InMemoryBlockRepository()
_audit_log = InMemoryAuditLog()
_event_bus = EventBus()

_payment_service = PaymentService(
    wallet=_wallet,
    fees=FakeFees(),
    billers=DemoBiller(_log),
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
