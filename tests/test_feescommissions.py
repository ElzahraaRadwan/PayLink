from decimal import Decimal

import pytest

from src.feescommissions.schemas import FeeCalculationRequest, FeeRule, FeeType
from src.feescommissions.service import FeeCommissionService, UnknownFeeRuleError


def test_fixed_and_percentage_fee_with_bounds() -> None:
    service = FeeCommissionService(
        rules={
            "electroco_v1": FeeRule(
                biller_code="electroco_v1",
                fee_type=FeeType.FIXED,
                fixed_amount=Decimal("5.00"),
                commission_rate=Decimal("0.01"),
            ),
            "aquaco": FeeRule(
                biller_code="aquaco",
                fee_type=FeeType.PERCENTAGE,
                percentage=Decimal("2.5"),
                min_fee=Decimal("3.00"),
                max_fee=Decimal("20.00"),
            ),
        }
    )

    electro_res = service.calculate(
        FeeCalculationRequest(biller_code="electroco_v1", principal_amount=Decimal("200.00"))
    )
    assert electro_res.fee_amount == Decimal("5.00")
    assert electro_res.commission_amount == Decimal("2.00")
    assert electro_res.total_amount == Decimal("205.00")

    aqua_res = service.calculate(
        FeeCalculationRequest(biller_code="aquaco", principal_amount=Decimal("50.00"))
    )
    assert aqua_res.fee_amount == Decimal("3.00")
    assert aqua_res.total_amount == Decimal("53.00")


def test_unknown_biller_fee_rule_raises() -> None:
    service = FeeCommissionService(rules={})
    with pytest.raises(UnknownFeeRuleError):
        service.calculate(
            FeeCalculationRequest(biller_code="topupnet", principal_amount=Decimal("100.00"))
        )