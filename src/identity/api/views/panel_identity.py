from collections.abc import Callable

from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from common.dtos import AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.infrastructure import build_account_api_gateway
from common.ports import AccountApiGateway
from identity.api.cookies import propagate_session_cookie
from identity.use_cases import (
    login_account,
    register_account,
    request_password_reset,
    resend_verification_email,
    reset_password,
    verify_email,
)

_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde.",
}


class PanelIdentityViewSet(ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []

    def register(self, request: Request) -> Response:
        return self._forward(
            request,
            lambda gateway, body, content_type: register_account(
                gateway,
                body,
                content_type,
                settings.PANEL_PUBLIC_ORIGIN,
            ),
        )

    def login(self, request: Request) -> Response:
        return self._forward(request, login_account)

    def verify_email(self, request: Request) -> Response:
        return self._forward(request, verify_email)

    def resend_verification(self, request: Request) -> Response:
        return self._forward(
            request,
            lambda gateway, body, content_type: resend_verification_email(
                gateway,
                body,
                content_type,
                settings.PANEL_PUBLIC_ORIGIN,
            ),
        )

    def forgot_password(self, request: Request) -> Response:
        return self._forward(
            request,
            lambda gateway, body, content_type: request_password_reset(
                gateway,
                body,
                content_type,
                settings.PANEL_PUBLIC_ORIGIN,
            ),
        )

    def reset_password(self, request: Request) -> Response:
        return self._forward(request, reset_password)

    def _forward(
        self,
        request: Request,
        operation: Callable[[AccountApiGateway, bytes, str | None], AccountIdentityResponse],
    ) -> Response:
        try:
            identity_response = operation(
                build_account_api_gateway(),
                request.body,
                request.META.get("CONTENT_TYPE"),
            )
        except AccountApiUnavailable:
            return Response(_UNAVAILABLE_BODY, status=503)
        response = Response(identity_response.body, status=identity_response.status_code)
        propagate_session_cookie(response, identity_response.fes_session_cookies)
        return response
