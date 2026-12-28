from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from common.errors import AccountApiUnavailable
from common.infrastructure import build_account_api_gateway
from identity.api.cookies import (
    apply_logout_cookies,
    build_account_request_context,
    propagate_account_cookies,
)
from identity.use_cases import logout_panel_session, resolve_panel_session

_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde.",
}


class PanelSessionViewSet(ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []

    def retrieve(self, request: Request) -> Response:
        context = build_account_request_context(request)
        try:
            payload = resolve_panel_session(build_account_api_gateway(), context)
        except AccountApiUnavailable:
            return Response(_UNAVAILABLE_BODY, status=503)
        response = Response(payload.body, status=payload.status_code)
        propagate_account_cookies(response, payload.set_cookie_headers)
        return response

    def destroy(self, request: Request) -> Response:
        context = build_account_request_context(request)
        try:
            result = logout_panel_session(build_account_api_gateway(), context)
        except AccountApiUnavailable:
            return Response(_UNAVAILABLE_BODY, status=503)
        response = Response(result.body, status=result.status_code)
        apply_logout_cookies(response, result.set_cookie_headers)
        return response
