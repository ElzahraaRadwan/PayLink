"""Tests for the Notifications module (FR-22, FR-23, hard case 5)."""
from __future__ import annotations

from decimal import Decimal

from src.notifications.notification_service import NotificationStatus
from src.notifications.templates import render
from src.payment_processing.payment import PaymentStatus as S
from tests.fakes import System


def paid_system() -> System:
    system = System()
    system.fund("cust-1", "1000.00")
    return system


def test_completed_payment_sends_an_sms_and_a_push():
    system = paid_system()
    result = system.pay("350.00")
    assert len(system.sms.sent) == 1 and len(system.push.sent) == 1
    assert result.reference in system.sms.sent[0]
    assert "352.50 EGP" in system.sms.sent[0]
    assert "completed" in system.push.sent[0]


def test_failed_payment_sends_an_sms_and_a_push_with_a_clear_reason():
    system = paid_system()
    system.biller.behaviour = "refuse"
    system.biller.refuse_reason = "Error code 17: bill not payable"
    system.pay("350.00")
    assert "Error code 17: bill not payable" in system.sms.sent[0]
    assert "Error code 17: bill not payable" in system.push.sent[0]


def test_rejected_payment_sends_nothing():
    system = System()
    system.fund("cust-1", "1.00")
    system.pay("350.00")
    assert system.sms.sent == [] and system.push.sent == []


def test_sms_provider_down_the_payment_still_completes_and_the_sms_ends_undelivered():  # hard case 5
    system = paid_system()
    system.sms.fail_times = 1000  # provider is down
    result = system.pay("350.00")
    assert result.status == S.COMPLETED
    assert system.wallet.held["cust-1"] == Decimal("0.00")  # money was charged normally
    sms = next(n for n in system.notifications.records if n.channel.value == "SMS")
    assert sms.status == NotificationStatus.PENDING  # waiting for the first retry
    for wait in (60, 300, 900):  # retried after 1, 5 and 15 minutes
        system.clock.advance(wait)
        assert system.notifications.run_due() == 1
    assert sms.status == NotificationStatus.UNDELIVERED
    assert sms.attempts == 4  # the first try + 3 retries
    assert sms.retry_count == 3
    assert system.sms.calls == 4
    assert sms.last_error == "provider down"
    system.clock.advance(3600)
    assert system.notifications.run_due() == 0  # nothing more is tried


def test_nothing_is_retried_before_the_delay():
    system = paid_system()
    system.sms.fail_times = 1000
    system.pay("350.00")
    system.clock.advance(59)
    assert system.notifications.run_due() == 0
    assert system.sms.calls == 1
    system.clock.advance(1)
    assert system.notifications.run_due() == 1


def test_a_notification_that_fails_twice_and_then_works_is_sent():
    system = paid_system()
    system.sms.fail_times = 2
    system.pay("350.00")
    sms = next(n for n in system.notifications.records if n.channel.value == "SMS")
    system.clock.advance(60)
    system.notifications.run_due()
    system.clock.advance(300)
    system.notifications.run_due()
    assert sms.status == NotificationStatus.SENT
    assert sms.attempts == 3
    assert sms.next_retry_at is None
    assert len(system.sms.sent) == 1


def test_a_failing_sms_does_not_stop_the_push():
    system = paid_system()
    system.sms.fail_times = 1000
    system.pay("350.00")
    assert len(system.push.sent) == 1


def test_a_failing_sms_on_a_failed_payment_still_leaves_it_refunded():
    system = paid_system()
    system.sms.fail_times = 1000
    system.biller.behaviour = "refuse"
    assert system.pay("350.00").status == S.REFUNDED


def test_retry_delays_are_read_from_configuration():
    from src.payment_processing.config import PaymentConfig

    system = System(PaymentConfig(notification_retry_delays_seconds=(30,)))
    system.fund("cust-1", "1000.00")
    system.sms.fail_times = 1000
    system.pay("350.00")
    system.clock.advance(30)
    system.notifications.run_due()
    sms = next(n for n in system.notifications.records if n.channel.value == "SMS")
    assert sms.status == NotificationStatus.UNDELIVERED
    assert system.sms.calls == 2  # first try + 1 retry


def test_unknown_payment_sends_a_being_processed_message():  # decision A7
    system = paid_system()
    system.biller.delay_seconds = 12
    system.pay("350.00")
    assert "being processed" in system.sms.sent[0]
    assert "being processed" in system.push.sent[0]


def test_the_unknown_message_is_sent_once_and_the_result_comes_later():
    system = paid_system()
    system.biller.delay_seconds = 12
    from src.payment_processing.ports import BillerResult, BillerStatus

    reference = system.pay("350.00").reference
    system.service.apply_biller_result(reference, BillerResult(BillerStatus.CONFIRMED))
    assert len(system.sms.sent) == 2
    assert "being processed" in system.sms.sent[0]
    assert "completed" in system.sms.sent[1]


def test_templates_show_money_with_two_decimals():
    text = render("payment_completed", reference="PL-1", amount=Decimal("5000"))
    assert text == "Your payment PL-1 of 5,000.00 EGP was completed."
