from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from categories.api.panel_session import PanelCategorySessionGuardMixin
from categories.api.views import PanelCategoryViewSet
from common.contracts.account_api import SESSION_COOKIE_NAME
from common.dtos import AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable, CatalogApiUnavailable


class _SessionGateway:
    def __init__(
        self,
        session: AccountSession | None = None,
        error: Exception | None = None,
    ):
        self._session = session or AccountSession(200, {}, True, "acc-1")
        self._error = error
        self.last_cookie = None

    def get_session(self, fes_session: str | None) -> AccountSession:
        self.last_cookie = fes_session
        if self._error:
            raise self._error
        return self._session


class _CatalogGateway:
    def __init__(
        self,
        response: ServiceResponse | None = None,
        error: Exception | None = None,
    ):
        self._response = response or ServiceResponse(status_code=200, body={"ok": True})
        self._error = error
        self.calls: list[tuple] = []

    def _record(self, *call) -> ServiceResponse:
        self.calls.append(call)
        if self._error:
            raise self._error
        return self._response

    def list_categories(self, owner_account_id):
        return self._record("list_categories", owner_account_id)

    def create_category(self, owner_account_id, body, content_type):
        return self._record("create_category", owner_account_id, body, content_type)

    def update_category(self, owner_account_id, category_id, body, content_type):
        return self._record(
            "update_category",
            owner_account_id,
            category_id,
            body,
            content_type,
        )

    def save_category_order(self, owner_account_id, body, content_type):
        return self._record("save_category_order", owner_account_id, body, content_type)

    def delete_category(self, owner_account_id, category_id):
        return self._record("delete_category", owner_account_id, category_id)


class _ProbeView(PanelCategorySessionGuardMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request) -> Response:
        raise NotFound


class PanelCategoryViewSetTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.session_gateway = _SessionGateway()

    def _call(
        self,
        action: str,
        method: str,
        path: str,
        catalog_gateway: _CatalogGateway,
        *,
        session_gateway: _SessionGateway | None = None,
        cookie: str | None = "tok",
        view_kwargs: dict | None = None,
        **request_kwargs,
    ):
        if cookie is not None:
            request_kwargs.setdefault("HTTP_COOKIE", f"{SESSION_COOKIE_NAME}={cookie}")
        view = PanelCategoryViewSet.as_view({method: action})
        request = getattr(self.factory, method)(path, **request_kwargs)
        with (
            patch.object(
                PanelCategoryViewSet,
                "_session_gateway",
                return_value=session_gateway or self.session_gateway,
            ),
            patch.object(
                PanelCategoryViewSet,
                "_catalog_gateway",
                return_value=catalog_gateway,
            ),
        ):
            return view(request, **(view_kwargs or {}))

    def test_list_forwards_session_owner(self):
        gateway = _CatalogGateway()

        response = self._call("list", "get", "/categories", gateway)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(gateway.calls, [("list_categories", "acc-1")])

    def test_create_forwards_session_owner_body_and_content_type(self):
        gateway = _CatalogGateway()
        raw_body = b'{"name":"ropa","ownerAccountId":"intruso"}'

        response = self._call(
            "create",
            "post",
            "/categories?ownerAccountId=intruso",
            gateway,
            data=raw_body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            gateway.calls,
            [("create_category", "acc-1", raw_body, "application/json")],
        )

    def test_create_forwards_full_multipart_content_type(self):
        gateway = _CatalogGateway()
        raw_body = b"--boundary\r\nContent-Disposition: form-data;\r\n\r\nropa\r\n--boundary--"

        response = self._call(
            "create",
            "post",
            "/categories",
            gateway,
            data=raw_body,
            content_type="multipart/form-data; boundary=boundary",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(gateway.calls[0][3], "multipart/form-data; boundary=boundary")

    def test_update_forwards_id_body_and_content_type(self):
        gateway = _CatalogGateway()
        raw_body = b'{"name":"nueva"}'

        response = self._call(
            "update",
            "put",
            "/categories/c9",
            gateway,
            view_kwargs={"category_id": "c9"},
            data=raw_body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            gateway.calls,
            [("update_category", "acc-1", "c9", raw_body, "application/json")],
        )

    def test_save_order_forwards_owner_body_and_content_type(self):
        gateway = _CatalogGateway()
        raw_body = b'[{"id":"c9","name":"Calzado","order":1}]'

        response = self._call(
            "save_order",
            "put",
            "/categories/order",
            gateway,
            data=raw_body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            gateway.calls,
            [("save_category_order", "acc-1", raw_body, "application/json")],
        )

    def test_destroy_forwards_id(self):
        gateway = _CatalogGateway()

        response = self._call(
            "destroy",
            "delete",
            "/categories/c9",
            gateway,
            view_kwargs={"category_id": "c9"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(gateway.calls, [("delete_category", "acc-1", "c9")])

    def test_missing_cookie_is_401_without_catalog_call(self):
        session = _SessionGateway(AccountSession(200, {}, False, None))
        catalog = _CatalogGateway()

        response = self._call(
            "list",
            "get",
            "/categories",
            catalog,
            session_gateway=session,
            cookie=None,
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"], "no_autenticado")
        self.assertIn("message", response.data)
        self.assertEqual(catalog.calls, [])

    def test_anonymous_session_is_401_without_catalog_call(self):
        session = _SessionGateway(AccountSession(200, {}, False, None))
        catalog = _CatalogGateway()

        response = self._call(
            "list",
            "get",
            "/categories",
            catalog,
            session_gateway=session,
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"], "no_autenticado")
        self.assertEqual(session.last_cookie, "tok")
        self.assertEqual(catalog.calls, [])

    def test_accounts_unavailable_is_503_without_catalog_call(self):
        session = _SessionGateway(error=AccountApiUnavailable())
        catalog = _CatalogGateway()

        response = self._call(
            "list",
            "get",
            "/categories",
            catalog,
            session_gateway=session,
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["error"], "servicio_no_disponible")
        self.assertIn("cuentas", response.data["message"])
        self.assertEqual(catalog.calls, [])

    def test_catalog_client_error_is_proxied(self):
        gateway = _CatalogGateway(
            response=ServiceResponse(status_code=404, body={"error": "no_encontrado"})
        )

        response = self._call(
            "destroy",
            "delete",
            "/categories/c9",
            gateway,
            view_kwargs={"category_id": "c9"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"error": "no_encontrado"})

    def test_catalog_server_error_is_503_and_keeps_cookie(self):
        gateway = _CatalogGateway(error=CatalogApiUnavailable())

        response = self._call("list", "get", "/categories", gateway)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["error"], "servicio_no_disponible")
        self.assertIn("catálogo", response.data["message"])
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.session_gateway.last_cookie, "tok")

    def test_non_guard_exception_is_handled_by_drf(self):
        view = _ProbeView.as_view()
        request = self.factory.get("/probe", HTTP_COOKIE=f"{SESSION_COOKIE_NAME}=tok")
        with patch.object(_ProbeView, "_session_gateway", return_value=self.session_gateway):
            response = view(request)

        self.assertEqual(response.status_code, 404)
