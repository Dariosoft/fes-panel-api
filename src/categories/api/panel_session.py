from common.infrastructure import build_account_api_gateway, build_catalog_api_gateway
from common.panel_session import CatalogPanelSessionGuardMixin
from common.ports import AccountApiGateway, CatalogApiGateway


class PanelCategorySessionGuardMixin(CatalogPanelSessionGuardMixin):
    unauthenticated_body = {
        "error": "no_autenticado",
        "message": "Debes iniciar sesión para gestionar las categorías.",
    }

    def _session_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _catalog_gateway(self) -> CatalogApiGateway:
        return build_catalog_api_gateway()
