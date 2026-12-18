from .schemas import BillerCategory, BillerCatalogResponse, BillerProfile


class UnknownBillerError(LookupError):
    """Raised when a requested biller code does not exist in the catalog."""


class InactiveBillerError(ValueError):
    """Raised when a biller exists in the catalog but is currently inactive."""


class BillerCatalogService:
    """In-memory catalog service managing biller profiles and activation checks."""

    def __init__(self, billers: list[BillerProfile] | None = None) -> None:
        self._billers: dict[str, BillerProfile] = {}
        for profile in billers or []:
            self.upsert_biller(profile)

    def upsert_biller(self, profile: BillerProfile) -> None:
        self._billers[profile.code.lower()] = profile

    def get_biller(self, code: str) -> BillerProfile:
        profile = self._billers.get(code.lower())
        if profile is None:
            raise UnknownBillerError(f"Unknown biller code: {code}")
        return profile

    def list_billers(
        self,
        *,
        active_only: bool = False,
        category: BillerCategory | None = None,
    ) -> list[BillerProfile]:
        items = list(self._billers.values())
        if active_only:
            items = [b for b in items if b.is_active]
        if category is not None:
            items = [b for b in items if b.category == category]
        return items

    def get_catalog_response(self, *, active_only: bool = False) -> BillerCatalogResponse:
        return BillerCatalogResponse(billers=self.list_billers(active_only=active_only))

    def ensure_active_biller(self, code: str) -> BillerProfile:
        profile = self.get_biller(code)
        if not profile.is_active:
            raise InactiveBillerError(f"Biller is inactive: {code}")
        return profile