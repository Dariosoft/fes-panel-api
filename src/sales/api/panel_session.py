from collections.abc import Callable

from rest_framework.response import Response

from common.dtos import ServiceResponse
from common.errors import OrderApiUnavailable
from common.infrastructure import build_account_api_gateway, build_order_api_gateway
from common.panel_session import PanelSessionGuardMixin
from common.ports import AccountApiGateway, OrderApiGateway
from identity.api.cookies import propagate_account_cookies

_ORDER_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de pedidos no está disponible. Inténtalo de nuevo más tarde.",
}


class PanelSalesSessionGuardMixin(PanelSessionGuardMixin):
    unauthenticated_body = {
        "error": "no_autenticado",
        "message": "Debes iniciar sesión para consultar las ventas.",
    }

    def _session_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _order_gateway(self) -> OrderApiGateway:
        return build_order_api_gateway()

    def _forward_order(
        self,
        operation: Callable[[OrderApiGateway], ServiceResponse],
    ) -> Response:
        try:
            result = operation(self._order_gateway())
        except OrderApiUnavailable:
            return Response(_ORDER_UNAVAILABLE_BODY, status=503)
        response = Response(result.body, status=result.status_code)
        propagate_account_cookies(response, result.set_cookie_headers)
        return response
