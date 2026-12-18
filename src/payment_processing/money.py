from decimal import Decimal


def egp(amount: Decimal) -> str:
    """Format an exact decimal amount for people, e.g. Decimal('5000') -> '5,000.00 EGP'."""
    return f"{amount:,.2f} EGP"
