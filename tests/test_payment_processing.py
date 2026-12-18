"""Tests for the Payment Processing module.

Each test name says which story / hard case from the brief it proves.
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from django.contrib.admin import actions
import pytest

from src.payment_processing.config import PaymentConfig
from src.payment_processing.payment import EVENTS, InvalidTransition, Payment, PaymentStatus
from src.payment_processing.payment import PaymentStatus as S
from src.payment_processing.payment_service import PaymentNotFound
from src.payment_processing.ports import BillerResult, BillerStatus, BillerTimeout, VerificationLevel
from tests.fakes import START, System

NOW = START

# ----------------------------------------------------------------------------------------
# US-11 / FR-11: the life cycle of section 2.5, nothing more and nothing less
# ----------------------------------------------------------------------------------------

# Copied from the table in section 2.5 of the brief: (from state, event) -> to state
ALLOWED = {
    (S.INITIATED, "funds_held"): S.FUNDS_HELD,
    (S.INITIATED, "reject"): S.REJECTED,
    (S.FUNDS_HELD, "send_to_biller"): S.SENT_TO_BILLER,
    (S.SENT_TO_BILLER, "complete"): S.COMPLETED,
    (S.SENT_TO_BILLER, "fail"): S.FAILED,
    (S.SENT_TO_BILLER, "time_out"): S.UNKNOWN,
    (S.UNKNOWN, "complete"): S.COMPLETED,
    (S.UNKNOWN, "fail"): S.FAILED,
    (S.FAILED, "refund"): S.REFUNDED,
}

PATH_TO = {
    S.INITIATED: [],
    S.FUNDS_HELD: ["funds_held"],
    S.SENT_TO_BILLER: ["funds_held", "send_to_biller"],
    S.COMPLETED: ["funds_held", "send_to_biller", "complete"],
    S.FAILED: ["funds_held", "send_to_biller", "fail"],
    S.UNKNOWN: ["funds_held", "send_to_biller", "time_out"],
    S.REJECTED: ["reject"],
    S.REFUNDED: ["funds_held", "send_to_biller", "fail", "refund"],
}


def fire(payment: Payment, event: str) -> None:
    if event in ("reject", "fail"):
        getattr(payment, event)("test reason", NOW)
    else:
        getattr(payment, event)(NOW)


def payment_in(status: S) -> Payment:
    payment = Payment("PL-TEST", "cust-1", "electroco", Decimal("100.00"), Decimal("2.50"), NOW)
    for event in PATH_TO[status]:
        fire(payment, event)
    assert payment.status == status
    return payment


@pytest.mark.parametrize("start,event,end", [(s, e, t) for (s, e), t in ALLOWED.items()])
def test_allowed_transition_moves_to_the_new_state(start, event, end):
    payment = payment_in(start)
    fire(payment, event)
    assert payment.status == end


NOT_ALLOWED = [(s, e) for s in S for e in EVENTS if (s, e) not in ALLOWED]


@pytest.mark.parametrize("start,event", NOT_ALLOWED)
def test_transition_not_in_section_2_5_is_rejected_and_state_unchanged(start, event):
    payment = payment_in(start)
    history_size = len(payment.history)
    with pytest.raises(InvalidTransition):
        fire(payment, event)
    assert payment.status == start
    assert len(payment.history) == history_size


@pytest.mark.parametrize("final", [S.COMPLETED, S.REJECTED, S.REFUNDED])
def test_final_states_accept_no_event(final):
    payment = payment_in(final)
    assert payment.is_final
    for event in EVENTS:
        with pytest.raises(InvalidTransition):
            fire(payment, event)


def test_every_state_change_is_in_the_history_with_a_reason():
    payment = payment_in(S.REFUNDED)
    changes = [(h.from_status, h.to_status) for h in payment.history]
    assert changes == [
        (None, S.INITIATED),
        (S.INITIATED, S.FUNDS_HELD),
        (S.FUNDS_HELD, S.SENT_TO_BILLER),
        (S.SENT_TO_BILLER, S.FAILED),
        (S.FAILED, S.REFUNDED),
    ]
    assert all(h.reason for h in payment.history)


# ----------------------------------------------------------------------------------------
# US-09 / FR-9 and US-12 / FR-12: pay a bill, hold before the biller, release on failure
# ----------------------------------------------------------------------------------------

def test_successful_payment_follows_the_steps_in_order():
    system = System()
    system.fund("cust-1", "1000.00")
    result = system.pay("350.00")
    assert result.status == S.COMPLETED
    payment = system.service.find(result.reference)
    assert [h.to_status for h in payment.history] == [
        S.INITIATED, S.FUNDS_HELD, S.SENT_TO_BILLER, S.COMPLETED,
    ]
    assert system.log == ["wallet.hold", "biller.pay", "wallet.charge"]  # hold BEFORE the biller
    assert payment.total == Decimal("352.50")
    assert system.wallet.fee_income == Decimal("2.50")
    assert system.wallet.available["cust-1"] == Decimal("647.50")
    assert system.wallet.held["cust-1"] == Decimal("0.00")


def test_insufficient_balance_is_rejected_and_the_biller_is_not_called():
    system = System()
    system.fund("cust-1", "100.00")
    result = system.pay("350.00")
    assert result.status == S.REJECTED
    assert "Insufficient balance" in result.message
    assert system.biller.pay_calls == 0
    assert system.wallet.available["cust-1"] == Decimal("100.00")


def test_biller_refusal_fails_the_payment_releases_the_hold_and_refunds():  # hard case 3
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "refuse"
    result = system.pay("350.00")
    assert result.status == S.REFUNDED
    assert "Error code 17" in result.message
    payment = system.service.find(result.reference)
    assert [h.to_status for h in payment.history][-3:] == [S.SENT_TO_BILLER, S.FAILED, S.REFUNDED]
    assert system.wallet.available["cust-1"] == Decimal("1000.00")  # everything came back
    assert system.wallet.held["cust-1"] == Decimal("0.00")
    assert system.wallet.count("release") == 1


def test_agent_payment_credits_40_percent_of_the_fee_when_completed():
    system = System()
    system.fund("cust-1", "1000.00")
    system.pay("100.00", agent="agent-9")
    assert system.wallet.commissions[0][:2] == ("agent-9", Decimal("1.00"))


def test_no_commission_when_the_payment_does_not_complete():
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "refuse"
    system.pay("100.00", agent="agent-9")
    assert system.wallet.commissions == []


# ----------------------------------------------------------------------------------------
# US-10 / FR-10: idempotency  (hard case 1)
# ----------------------------------------------------------------------------------------

def test_same_idempotency_key_returns_the_first_result_and_charges_once():
    system = System()
    system.fund("cust-1", "1000.00")
    first = system.pay("350.00", key="K1")
    second = system.pay("350.00", key="K1")
    assert second == first
    assert system.wallet.count("hold") == 1
    assert system.biller.pay_calls == 1
    assert system.wallet.available["cust-1"] == Decimal("647.50")  # charged once


def test_two_identical_requests_at_the_same_time_create_one_payment():
    system = System()
    system.fund("cust-1", "1000.00")
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: system.pay("350.00", key="K2"), range(2)))
    assert results[0] == results[1]
    assert system.wallet.count("hold") == 1


def test_different_keys_are_different_payments():
    system = System()
    system.fund("cust-1", "1000.00")
    a = system.pay("10.00", key="A")
    b = system.pay("10.00", key="B")
    assert a.reference != b.reference


# ----------------------------------------------------------------------------------------
# US-18 / FR-18: limits, with a clear reason. Values come from configuration.
# ----------------------------------------------------------------------------------------

@pytest.fixture
def no_fee_system():
    system = System()
    system.fees.fee = Decimal("0.00")
    system.fund("cust-1", "1000000.00")
    return system


def test_payment_below_the_minimum_is_rejected_with_a_reason(no_fee_system):
    result = no_fee_system.pay("4.99")
    assert result.status == S.REJECTED
    assert "minimum of 5.00 EGP" in result.message


def test_payment_of_exactly_the_minimum_is_accepted(no_fee_system):
    assert no_fee_system.pay("5.00").status == S.COMPLETED


def test_payment_above_the_maximum_is_rejected_with_a_reason(no_fee_system):
    result = no_fee_system.pay("10000.01")
    assert result.status == S.REJECTED
    assert "maximum of 10,000.00 EGP" in result.message


def test_payment_of_exactly_the_maximum_is_accepted(no_fee_system):
    no_fee_system.accounts.levels["cust-1"] = VerificationLevel.VERIFIED  # Basic daily limit is 5,000.00
    assert no_fee_system.pay("10000.00").status == S.COMPLETED


def test_basic_customer_cannot_pass_5000_per_day(no_fee_system):
    assert no_fee_system.pay("4000.00").status == S.COMPLETED
    result = no_fee_system.pay("1000.01")
    assert result.status == S.REJECTED
    assert "daily limit of 5,000.00 EGP" in result.message
    assert no_fee_system.pay("1000.00").status == S.COMPLETED  # exactly 5,000.00 is allowed


def test_verified_customer_cannot_pass_30000_per_day(no_fee_system):
    no_fee_system.accounts.levels["cust-1"] = VerificationLevel.VERIFIED
    for _ in range(3):
        assert no_fee_system.pay("10000.00").status == S.COMPLETED
    result = no_fee_system.pay("5.00")
    assert result.status == S.REJECTED
    assert "daily limit of 30,000.00 EGP" in result.message


def test_a_rejected_payment_does_not_hold_any_money(no_fee_system):
    no_fee_system.pay("4.99")
    assert no_fee_system.wallet.count("hold") == 0


def test_limits_are_read_from_configuration_on_every_payment(no_fee_system):
    no_fee_system.config = PaymentConfig(max_payment=Decimal("500.00"))  # admin changed it
    result = no_fee_system.pay("500.01")
    assert result.status == S.REJECTED
    assert "500.00 EGP" in result.message


# ----------------------------------------------------------------------------------------
# US-19 / FR-19 and US-21 / FR-21: velocity rule and blocked accounts
# ----------------------------------------------------------------------------------------

def test_the_sixth_payment_in_60_seconds_is_rejected_and_blocks_the_account(no_fee_system):
    for _ in range(5):
        assert no_fee_system.pay("10.00").status == S.COMPLETED
    sixth = no_fee_system.pay("10.00")
    assert sixth.status == S.REJECTED
    assert "blocked for 10 minutes" in sixth.message
    seventh = no_fee_system.pay("10.00")  # during the block
    assert seventh.status == S.REJECTED
    assert "blocked" in seventh.message


def test_the_block_ends_after_10_minutes(no_fee_system):
    for _ in range(6):
        no_fee_system.pay("10.00")
    no_fee_system.clock.advance(599)
    assert no_fee_system.pay("10.00").status == S.REJECTED
    no_fee_system.clock.advance(2)  # 601 seconds after the block started
    assert no_fee_system.pay("10.00").status == S.COMPLETED


def test_payments_spread_over_more_than_60_seconds_are_not_blocked(no_fee_system):
    for _ in range(8):
        assert no_fee_system.pay("10.00").status == S.COMPLETED
        no_fee_system.clock.advance(20)


def test_support_can_block_and_unblock_an_account_and_it_is_audited(no_fee_system):
    no_fee_system.block_service.block("cust-1", "support-7", "suspected fraud")
    assert no_fee_system.pay("10.00").status == S.REJECTED
    no_fee_system.block_service.unblock("cust-1", "support-7", "checked, all fine")
    assert no_fee_system.pay("10.00").status == S.COMPLETED
    actions = [e.action for e in no_fee_system.audit.entries]
    assert "ACCOUNT_BLOCKED" in actions
    assert "ACCOUNT_UNBLOCKED" in actions
    assert no_fee_system.audit.entries[0].actor == "support-7"
    assert no_fee_system.audit.entries[0].reason == "suspected fraud"


# ----------------------------------------------------------------------------------------
# US-13 / FR-13: timeout -> Unknown -> re-query after 1, 5 and 15 minutes  (hard case 2)
# ----------------------------------------------------------------------------------------

def test_biller_that_answers_after_12_seconds_makes_the_payment_unknown_and_keeps_the_money_held():
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.delay_seconds = 12  # the timeout is 10 seconds
    result = system.pay("350.00")
    assert result.status == S.UNKNOWN
    assert "being processed" in result.message
    assert system.wallet.held["cust-1"] == Decimal("352.50")
    assert system.wallet.count("release") == 0
    assert system.wallet.count("charge") == 0


def test_the_biller_is_called_with_the_configured_timeout():
    system = System(PaymentConfig(biller_timeout_seconds=3))
    system.fund("cust-1", "1000.00")
    system.biller.delay_seconds = 4
    assert system.pay("10.00").status == S.UNKNOWN


def make_unknown(system: System) -> str:
    system.fund("cust-1", "1000.00")
    system.biller.delay_seconds = 12
    return system.pay("350.00").reference


def test_unknown_payment_is_requeried_after_1_5_and_15_minutes_then_waits_for_reconciliation():
    system = System()
    reference = make_unknown(system)
    for expected_calls, wait in [(1, 60), (2, 240), (3, 600)]:  # t = 1, 5, 15 minutes
        system.clock.advance(wait)
        system.service.retries.run_due()
        assert system.biller.status_calls == expected_calls
    payment = system.service.find(reference)
    assert payment.status == S.UNKNOWN
    assert payment.awaiting_reconciliation
    system.clock.advance(3600)
    system.service.retries.run_due()
    assert system.biller.status_calls == 3  # only 3 attempts


def test_nothing_is_requeried_before_one_minute():
    system = System()
    make_unknown(system)
    system.clock.advance(59)
    system.service.retries.run_due()
    assert system.biller.status_calls == 0


def test_unknown_payment_is_never_refunded_automatically():
    system = System()
    reference = make_unknown(system)
    system.biller.status_answers = [BillerTimeout("slow"), BillerTimeout("slow"), BillerTimeout("slow")]
    for wait in (60, 240, 600, 3600):
        system.clock.advance(wait)
        system.service.retries.run_due()
    assert system.service.find(reference).status == S.UNKNOWN
    assert system.wallet.count("release") == 0
    assert system.wallet.held["cust-1"] == Decimal("352.50")


def test_requery_that_confirms_completes_the_payment_and_stops_asking():
    system = System()
    reference = make_unknown(system)
    system.biller.status_answers = [BillerResult(BillerStatus.CONFIRMED)]
    system.clock.advance(60)
    system.service.retries.run_due()
    assert system.service.find(reference).status == S.COMPLETED
    assert system.wallet.count("charge") == 1
    system.clock.advance(3600)
    system.service.retries.run_due()
    assert system.biller.status_calls == 1  # the 5 and 15 minute re-queries were cancelled


def test_requery_that_refuses_fails_the_payment_and_refunds_it():
    system = System()
    reference = make_unknown(system)
    system.biller.status_answers = [BillerResult(BillerStatus.REFUSED, "No such bill")]
    system.clock.advance(60)
    system.service.retries.run_due()
    assert system.service.find(reference).status == S.REFUNDED
    assert system.wallet.available["cust-1"] == Decimal("1000.00")


# ----------------------------------------------------------------------------------------
# Late answers (TopUpNet callback, FR-14, hard case 6): applied once, duplicates ignored
# ----------------------------------------------------------------------------------------

def test_duplicate_success_callbacks_complete_the_payment_only_once():
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    result = system.pay("100.00")
    assert result.status == S.SENT_TO_BILLER
    success = BillerResult(BillerStatus.CONFIRMED)
    system.service.apply_biller_result(result.reference, success)
    system.service.apply_biller_result(result.reference, success)  # duplicate: ignored
    assert system.service.find(result.reference).status == S.COMPLETED
    assert system.wallet.count("charge") == 1


def test_duplicate_callbacks_at_the_same_moment_complete_the_payment_only_once():
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    reference = system.pay("100.00").reference
    success = BillerResult(BillerStatus.CONFIRMED)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: system.service.apply_biller_result(reference, success), range(4)))
    assert system.wallet.count("charge") == 1


def test_accepted_by_the_biller_stays_sent_to_biller_until_the_callback():  # decision A1
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    reference = system.pay("100.00").reference
    system.clock.advance(9)
    system.service.retries.run_due()
    assert system.service.find(reference).status == S.SENT_TO_BILLER


def test_no_callback_within_the_timeout_makes_the_payment_unknown_and_keeps_the_money_held():  # A1
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    reference = system.pay("100.00").reference
    system.clock.advance(10)
    system.service.retries.run_due()
    payment = system.service.find(reference)
    assert payment.status == S.UNKNOWN
    assert system.wallet.held["cust-1"] == Decimal("102.50")
    assert system.wallet.count("release") == 0
    system.clock.advance(60)  # now the normal re-query rules apply
    system.service.retries.run_due()
    assert system.biller.status_calls == 1


def test_a_callback_that_arrives_in_time_completes_the_payment_and_the_deadline_does_nothing():  # A1
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    reference = system.pay("100.00").reference
    system.service.apply_biller_result(reference, BillerResult(BillerStatus.CONFIRMED))
    system.clock.advance(60)
    system.service.retries.run_due()
    assert system.service.find(reference).status == S.COMPLETED
    assert system.biller.status_calls == 0


def test_a_callback_that_arrives_after_unknown_completes_the_payment():  # Unknown -> Completed
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "accept"
    reference = system.pay("100.00").reference
    system.clock.advance(10)
    system.service.retries.run_due()
    system.service.apply_biller_result(reference, BillerResult(BillerStatus.CONFIRMED))
    assert system.service.find(reference).status == S.COMPLETED


def test_the_payment_keeps_the_idempotency_key_and_the_commission_amount():  # domain class + ER
    system = System()
    system.fund("cust-1", "1000.00")
    reference = system.pay("100.00", key="K-77", agent="agent-9").reference
    payment = system.service.find(reference)
    assert payment.idempotency_key == "K-77"
    assert payment.commission_amount == Decimal("1.00")


# ----------------------------------------------------------------------------------------
# Hard case 4: two payments at the same moment, the balance covers only one
# ----------------------------------------------------------------------------------------

def test_two_payments_at_the_same_moment_one_succeeds_and_the_other_is_rejected():
    for _ in range(20):  # repeat to make a race visible if there is one
        system = System()
        system.fees.fee = Decimal("0.00")
        system.fund("cust-1", "100.00")
        system.wallet.barrier = threading.Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _, s=system: s.pay("60.00"), range(2)))
        assert sorted(r.status.value for r in results) == ["Completed", "Rejected"]
        assert system.wallet.available["cust-1"] >= Decimal("0.00")
        assert system.wallet.available["cust-1"] == Decimal("40.00")


# ----------------------------------------------------------------------------------------
# US-20 / FR-20: support searches a payment by reference and sees its full history
# ----------------------------------------------------------------------------------------

def test_support_finds_a_payment_by_reference_with_its_full_history():
    system = System()
    system.fund("cust-1", "1000.00")
    system.biller.behaviour = "refuse"
    reference = system.pay("100.00").reference
    payment = system.service.find(reference)
    assert payment.reference == reference
    assert [h.to_status for h in payment.history] == [
        S.INITIATED, S.FUNDS_HELD, S.SENT_TO_BILLER, S.FAILED, S.REFUNDED,
    ]


def test_searching_a_reference_that_does_not_exist_raises_not_found():
    with pytest.raises(PaymentNotFound):
        System().service.find("PL-DOES-NOT-EXIST")


# ----------------------------------------------------------------------------------------
# Configuration file
# ----------------------------------------------------------------------------------------

def test_configuration_loads_from_json_with_exact_decimals(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text('{"max_payment": "250.50", "retry_delays_seconds": [30, 90]}')
    config = PaymentConfig.from_json(path)
    assert config.max_payment == Decimal("250.50")
    assert config.retry_delays_seconds == (30, 90)
    assert config.min_payment == Decimal("5.00")  # untouched values keep the brief's default


def test_shipped_configuration_file_matches_the_brief():
    config = PaymentConfig.from_json("src/payment_processing/payment_rules.json")
    assert config == PaymentConfig()
    assert (config.min_payment, config.max_payment) == (Decimal("5.00"), Decimal("10000.00"))
    assert (config.daily_limit_basic, config.daily_limit_verified) == (
        Decimal("5000.00"), Decimal("30000.00"),
    )


# ----------------------------------------------------------------------------------------
# REST API
# ----------------------------------------------------------------------------------------

fastapi = pytest.importorskip("fastapi")


@pytest.fixture
def api():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.payment_processing.routes import create_router

    system = System()
    system.fund("cust-1", "1000.00")
    app = FastAPI()
    app.include_router(create_router(system.service, system.block_service))
    return TestClient(app), system


BODY = {"customer_id": "cust-1", "biller_id": "electroco", "amount": "350.00",
        "biller_fields": {"meter_number": "123456"}}


def test_api_pay_and_repeat_with_the_same_key_returns_the_same_payment(api):
    client, system = api
    first = client.post("/payments", json=BODY, headers={"Idempotency-Key": "K9"})
    second = client.post("/payments", json=BODY, headers={"Idempotency-Key": "K9"})
    assert first.status_code == 200
    assert first.json()["status"] == "Completed"
    assert second.json() == first.json()
    assert system.wallet.count("hold") == 1


def test_api_get_payment_returns_history_and_money_as_exact_text(api):
    client, _ = api
    reference = client.post("/payments", json=BODY, headers={"Idempotency-Key": "K10"}).json()["reference"]
    detail = client.get(f"/payments/{reference}").json()
    assert detail["total"] == "352.50"
    assert [h["to_status"] for h in detail["history"]][-1] == "Completed"


def test_api_unknown_reference_is_404(api):
    client, _ = api
    assert client.get("/payments/PL-NOPE").status_code == 404


def test_api_block_then_payment_is_rejected_then_unblock(api):
    client, _ = api
    note = {"actor": "support-1", "reason": "check"}
    assert client.post("/accounts/cust-1/block", json=note).status_code == 204
    blocked = client.post("/payments", json=BODY, headers={"Idempotency-Key": "K11"}).json()
    assert blocked["status"] == "Rejected"
    assert client.post("/accounts/cust-1/unblock", json=note).status_code == 204
    ok = client.post("/payments", json=BODY, headers={"Idempotency-Key": "K12"}).json()
    assert ok["status"] == "Completed"


def test_api_requires_an_idempotency_key(api):
    client, _ = api
    assert client.post("/payments", json=BODY).status_code == 422

def test_audit_log_records_money_movements() -> None:
    sys = System()
    sys.fund("cust-1", "500.00")

    res = sys.pay("100.00", customer="cust-1", key="audit-key-1")
    assert res.status == PaymentStatus.COMPLETED

    actions = [entry.action for entry in sys.audit.entries]
    assert "HOLD_FUNDS" in actions
    assert "COMMIT_HOLD" in actions

def test_audit_log_records_agent_commission() -> None:
    sys = System()
    sys.fund("cust-1", "500.00")
    res = sys.pay("100.00", customer="cust-1", agent="agent-7", key="audit-agent-1")
    assert res.status == PaymentStatus.COMPLETED
    assert any(e.action == "AGENT_COMMISSION" and e.actor == "agent-7" for e in sys.audit.entries)

def test_audit_log_records_rejected_payment() -> None:
    sys = System()
    sys.fund("cust-1", "10.00")
    res = sys.pay("100.00", customer="cust-1", key="audit-reject-1")
    assert res.status == PaymentStatus.REJECTED
    assert any(e.action == "PAYMENT_REJECTED" for e in sys.audit.entries)
