from decimal import Decimal, ROUND_HALF_UP

from .schemas import FeeCalculationRequest, FeeCalculationResult, FeeRule, FeeType

TWO_PLACES = Decimal("0.01")


class UnknownFeeRuleError(LookupError):
    """Raised when no fee rule exists for the requested biller code."""


class FeeCommissionService:
    """Calculates customer fees and internal commissions using exact Decimal math."""

    def __init__(self, rules: dict[str, FeeRule] | None = None) -> None:
        self._rules: dict[str, FeeRule] = {
            code.lower(): rule for code, rule in (rules or {}).items()
        }

    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    def calculate(self, request: FeeCalculationRequest) -> FeeCalculationResult:
        rule = self._rules.get(request.biller_code.lower())
        if rule is None:
            raise UnknownFeeRuleError(f"No fee rule found for biller: {request.biller_code}")

        principal = self._quantize(request.principal_amount)

        if rule.fee_type == FeeType.FIXED:
            raw_fee = rule.fixed_amount
        else:
            raw_fee = (principal * rule.percentage) / Decimal("100")

        if rule.min_fee is not None:
            raw_fee = max(raw_fee, rule.min_fee)
        if rule.max_fee is not None:
            raw_fee = min(raw_fee, rule.max_fee)

        fee_amount = self._quantize(raw_fee)
        commission_amount = self._quantize(principal * rule.commission_rate)
        total_amount = self._quantize(principal + fee_amount)

        return FeeCalculationResult(
            biller_code=request.biller_code,
            principal_amount=principal,
            fee_amount=fee_amount,
            commission_amount=commission_amount,
            total_amount=total_amount,
            currency=request.currency,
        )