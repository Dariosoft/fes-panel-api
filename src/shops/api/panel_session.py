from collections.abc import Callable

from rest_framework.response import Response

from common.dtos import ServiceResponse
from common.errors import AccountApiUnavailable
from common.infrastructure import build_account_api_gateway
from common.panel_session import PanelSessionGuardMixin
from common.ports import AccountApiGateway
from identity.api.cookies import propagate_account_cookies

_ACCOUNT_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde.",
}


class PanelShopSpecsSessionGuardMixin(PanelSessionGuardMixin):
    unauthenticated_body = {
        "error": "no_autenticado",
        "message": "Debes iniciar sesión para configurar la tienda.",
    }

    def _session_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _account_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _forward_account(
        self,
        operation: Callable[[AccountApiGateway], ServiceResponse],
    ) -> Response:
        try:
            result = operation(self._account_gateway())
        except AccountApiUnavailable:
            return Response(_ACCOUNT_UNAVAILABLE_BODY, status=503)
        response = Response(result.body, status=result.status_code)
        propagate_account_cookies(response, result.set_cookie_headers)
        return response
