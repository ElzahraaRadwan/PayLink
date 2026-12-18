"""Message templates (one place to change the wording)."""
from __future__ import annotations

from decimal import Decimal

from src.payment_processing.money import egp

TEMPLATES = {
    "payment_processing": (
        "Your payment {reference} of {amount} is being processed. We will tell you the result soon."
    ),
    "payment_completed": "Your payment {reference} of {amount} was completed.",
    "payment_failed": (
        "Your payment {reference} of {amount} failed: {reason}. "
        "The money was returned to your wallet."
    ),
}


def render(key: str, *, reference: str, amount: Decimal, reason: str = "") -> str:
    return TEMPLATES[key].format(reference=reference, amount=egp(amount), reason=reason)
