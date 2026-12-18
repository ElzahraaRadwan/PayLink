import pytest

from src.billercatalog.schemas import BillerCategory, BillerProfile
from src.billercatalog.service import BillerCatalogService, InactiveBillerError, UnknownBillerError


def test_get_and_list_active_billers() -> None:
    catalog = BillerCatalogService(
        [
            BillerProfile(
                code="electroco_v1",
                name="ElectroCo v1",
                category=BillerCategory.ELECTRICITY,
                is_active=True,
            ),
            BillerProfile(code="aquaco", name="AquaCo", category=BillerCategory.WATER, is_active=False),
            BillerProfile(
                code="topupnet",
                name="TopUpNet",
                category=BillerCategory.MOBILE_TOPUP,
                is_active=True,
                is_async=True,
            ),
        ]
    )

    active = catalog.list_billers(active_only=True)
    assert [b.code for b in active] == ["electroco_v1", "topupnet"]

    profile = catalog.get_biller("electroco_v1")
    assert profile.category == BillerCategory.ELECTRICITY


def test_ensure_active_biller_raises_for_unknown_or_inactive() -> None:
    catalog = BillerCatalogService(
        [
            BillerProfile(code="aquaco", name="AquaCo", category=BillerCategory.WATER, is_active=False),
        ]
    )

    with pytest.raises(UnknownBillerError):
        catalog.ensure_active_biller("missing_biller")

    with pytest.raises(InactiveBillerError):
        catalog.ensure_active_biller("aquaco")