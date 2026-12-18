from collections.abc import Callable

from rest_framework.response import Response

from common.dtos import ServiceResponse
from common.errors import AnalyticsApiTimeout, AnalyticsApiUnavailable
from common.infrastructure import build_account_api_gateway, build_analytics_api_gateway
from common.panel_session import PanelSessionGuardMixin
from common.ports import AccountApiGateway, AnalyticsApiGateway

_ANALYTICS_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de analítica no está disponible. Inténtalo de nuevo más tarde.",
}
_ANALYTICS_TIMEOUT_BODY = {
    "error": "tiempo_de_espera_agotado",
    "message": "El servicio de analítica tardó demasiado en responder. "
    "Inténtalo de nuevo más tarde.",
}


class PanelAnalyticsSessionGuardMixin(PanelSessionGuardMixin):
    account_id_attribute = "tenant_id"
    unauthenticated_body = {
        "error": "no_autenticado",
        "message": "Debes iniciar sesión para consultar la analítica.",
    }

    def _session_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _analytics_gateway(self) -> AnalyticsApiGateway:
        return build_analytics_api_gateway()

    def _forward(
        self,
        operation: Callable[[AnalyticsApiGateway], ServiceResponse],
    ) -> Response:
        try:
            result = operation(self._analytics_gateway())
        except AnalyticsApiTimeout:
            return Response(_ANALYTICS_TIMEOUT_BODY, status=504)
        except AnalyticsApiUnavailable:
            return Response(_ANALYTICS_UNAVAILABLE_BODY, status=502)
        return Response(result.body, status=result.status_code)
