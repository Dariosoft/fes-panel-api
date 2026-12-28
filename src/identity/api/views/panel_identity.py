from collections.abc import Callable

from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.infrastructure import build_account_api_gateway
from common.ports import AccountApiGateway
from identity.api.cookies import build_account_request_context, propagate_account_cookies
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
            lambda gateway, identity_request: register_account(
                gateway,
                identity_request,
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
            lambda gateway, identity_request: resend_verification_email(
                gateway,
                identity_request,
                settings.PANEL_PUBLIC_ORIGIN,
            ),
        )

    def forgot_password(self, request: Request) -> Response:
        return self._forward(
            request,
            lambda gateway, identity_request: request_password_reset(
                gateway,
                identity_request,
                settings.PANEL_PUBLIC_ORIGIN,
            ),
        )

    def reset_password(self, request: Request) -> Response:
        return self._forward(request, reset_password)

    def _forward(
        self,
        request: Request,
        operation: Callable[[AccountApiGateway, AccountIdentityRequest], AccountIdentityResponse],
    ) -> Response:
        identity_request = AccountIdentityRequest(
            body=request.body,
            content_type=request.META.get("CONTENT_TYPE"),
            context=build_account_request_context(request),
        )
        try:
            identity_response = operation(build_account_api_gateway(), identity_request)
        except AccountApiUnavailable:
            return Response(_UNAVAILABLE_BODY, status=503)
        response = Response(identity_response.body, status=identity_response.status_code)
        propagate_account_cookies(response, identity_response.set_cookie_headers)
        return response
