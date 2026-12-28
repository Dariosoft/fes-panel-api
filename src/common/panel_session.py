from collections.abc import Callable

from rest_framework.exceptions import APIException
from rest_framework.request import Request
from rest_framework.response import Response

from common.contracts.account_api import CSRF_HEADER_NAME
from common.dtos import AccountRequestContext, ServiceResponse
from common.errors import AccountApiUnavailable, CatalogApiUnavailable
from common.ports import AccountApiGateway, CatalogApiGateway

_SESSION_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde.",
}
_CATALOG_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de catálogo no está disponible. Inténtalo de nuevo más tarde.",
}


class _SessionUnavailable(APIException):
    status_code = 503
    default_code = "servicio_no_disponible"


class _Unauthenticated(APIException):
    status_code = 401
    default_code = "no_autenticado"


class PanelSessionGuardMixin:
    account_id_attribute = "owner_account_id"
    session_unavailable_body = _SESSION_UNAVAILABLE_BODY
    unauthenticated_body: dict[str, str] = {}

    def _session_gateway(self) -> AccountApiGateway:
        raise NotImplementedError

    def initial(self, request: Request, *args, **kwargs) -> None:
        super().initial(request, *args, **kwargs)
        context = AccountRequestContext.from_cookies(
            request.COOKIES,
            request.headers.get(CSRF_HEADER_NAME),
        )
        try:
            session = self._session_gateway().get_session(context)
        except AccountApiUnavailable:
            raise _SessionUnavailable from None
        except Exception as exc:
            raise _SessionUnavailable from exc
        if not session.authenticated or not session.account_id:
            raise _Unauthenticated
        setattr(self, self.account_id_attribute, session.account_id)

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, _SessionUnavailable):
            return Response(self.session_unavailable_body, status=503)
        if isinstance(exc, _Unauthenticated):
            return Response(self.unauthenticated_body, status=401)
        return super().handle_exception(exc)


class CatalogPanelSessionGuardMixin(PanelSessionGuardMixin):
    catalog_unavailable_body = _CATALOG_UNAVAILABLE_BODY

    def _catalog_gateway(self) -> CatalogApiGateway:
        raise NotImplementedError

    def _forward(
        self,
        operation: Callable[[CatalogApiGateway], ServiceResponse],
    ) -> Response:
        try:
            result = operation(self._catalog_gateway())
        except CatalogApiUnavailable:
            return Response(self.catalog_unavailable_body, status=503)
        return Response(result.body, status=result.status_code)
