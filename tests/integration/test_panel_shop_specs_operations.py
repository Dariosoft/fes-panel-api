from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from common.contracts.account_api import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from common.dtos import AccountRequestContext, AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable

_SHOP_SPECS = {
    "id": "spec-1",
    "shopId": "shop-1",
    "whatsappPhone": "+5215555555555",
    "contactEmail": "shop@example.com",
    "contactMethod": "whatsapp",
}


class _AccountGateway:
    def __init__(
        self,
        session: AccountSession | None = None,
        session_error: Exception | None = None,
        response: ServiceResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self._session = session or AccountSession(
            status_code=200,
            body={"authenticated": True, "id": "acc-1"},
            authenticated=True,
            account_id="acc-1",
        )
        self._session_error = session_error
        self._response = response or ServiceResponse(status_code=200, body=_SHOP_SPECS)
        self._error = error
        self.calls: list[tuple] = []

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        self.calls.append(("get_session", context))
        if self._session_error:
            raise self._session_error
        return self._session

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("get_shop_specs", context, query_string))
        if self._error:
            raise self._error
        return self._response

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("save_shop_specs", context, body, content_type, query_string))
        if self._error:
            raise self._error
        return self._response


class PanelShopSpecsOperationTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        self.client.cookies[CSRF_COOKIE_NAME] = "csrf"

    def _run(self, method: str, path: str, gateway: _AccountGateway, **kwargs):
        with patch(
            "shops.api.panel_session.build_account_api_gateway",
            lambda: gateway,
        ):
            return getattr(self.client, method)(path, **kwargs)

    def test_get_specs_without_valid_session_returns_401_without_forwarding(self):
        gateway = _AccountGateway(
            session=AccountSession(
                status_code=200,
                body={"authenticated": False},
                authenticated=False,
                account_id=None,
            )
        )

        response = self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "no_autenticado")
        self.assertIn("message", response.json())
        self.assertEqual(
            [call[0] for call in gateway.calls],
            ["get_session"],
        )
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_get_specs_when_accounts_down_returns_503_without_forwarding(self):
        gateway = _AccountGateway(session_error=AccountApiUnavailable())

        response = self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "error": "servicio_no_disponible",
                "message": "El servicio de cuentas no está disponible. "
                "Inténtalo de nuevo más tarde.",
            },
        )
        self.assertEqual([call[0] for call in gateway.calls], ["get_session"])
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_get_specs_forwards_context_raw_query_and_propagates_object(self):
        gateway = _AccountGateway()

        response = self._run(
            "get",
            "/panel/shop/specs?filter=a%2Fb&page=1&size=20",
            gateway,
            HTTP_X_XSRF_TOKEN="csrf",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), _SHOP_SPECS)
        self.assertEqual(set(response.json()), set(_SHOP_SPECS))
        for forbidden in ("label", "value", "type", "description", "extras"):
            self.assertNotIn(forbidden, response.json())
        self.assertNotIsInstance(response.json(), list)
        self.assertEqual(
            [call[0] for call in gateway.calls],
            ["get_session", "get_shop_specs"],
        )
        session_context = gateway.calls[0][1]
        specs_context = gateway.calls[1][1]
        self.assertEqual(session_context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(specs_context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(specs_context.cookie_value(CSRF_COOKIE_NAME), "csrf")
        self.assertEqual(specs_context.csrf_token, "csrf")
        self.assertEqual(gateway.calls[1][2], "filter=a%2Fb&page=1&size=20")

    def test_get_specs_without_query_forwards_empty_query(self):
        gateway = _AccountGateway()

        self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(gateway.calls[1], ("get_shop_specs", gateway.calls[1][1], ""))

    def test_put_specs_forwards_body_content_type_context_and_query(self):
        body = (
            b'{"whatsappPhone":"+5215555555555",'
            b'"contactEmail":"shop@example.com","contactMethod":"whatsapp"}'
        )
        gateway = _AccountGateway()

        response = self._run(
            "put",
            "/panel/shop/specs?trace=1",
            gateway,
            data=body,
            content_type="application/json; charset=utf-8",
            HTTP_X_XSRF_TOKEN="csrf",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), _SHOP_SPECS)
        self.assertEqual(
            [call[0] for call in gateway.calls],
            ["get_session", "save_shop_specs"],
        )
        name, context, forwarded_body, content_type, query_string = gateway.calls[1]
        self.assertEqual(name, "save_shop_specs")
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(context.cookie_value(CSRF_COOKIE_NAME), "csrf")
        self.assertEqual(context.csrf_token, "csrf")
        self.assertEqual(forwarded_body, body)
        self.assertEqual(content_type, "application/json; charset=utf-8")
        self.assertEqual(query_string, "trace=1")

    def test_get_specs_propagates_client_error_verbatim(self):
        error_body = {"error": "sin_specs", "message": "No hay configuración."}
        gateway = _AccountGateway(response=ServiceResponse(status_code=404, body=error_body))

        response = self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), error_body)

    def test_put_specs_propagates_validation_rejection_verbatim(self):
        error_body = {"error": "datos_invalidos", "message": "Teléfono inválido."}
        gateway = _AccountGateway(response=ServiceResponse(status_code=422, body=error_body))

        response = self._run(
            "put",
            "/panel/shop/specs",
            gateway,
            data=b'{"whatsappPhone":""}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), error_body)

    def test_get_specs_upstream_unavailable_returns_503_and_keeps_session(self):
        gateway = _AccountGateway(error=AccountApiUnavailable())

        response = self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "error": "servicio_no_disponible",
                "message": "El servicio de cuentas no está disponible. "
                "Inténtalo de nuevo más tarde.",
            },
        )
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_put_specs_upstream_unavailable_returns_503_and_keeps_session(self):
        gateway = _AccountGateway(error=AccountApiUnavailable())

        response = self._run(
            "put",
            "/panel/shop/specs",
            gateway,
            data=b'{"whatsappPhone":"+5215555555555"}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "servicio_no_disponible")
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_get_specs_propagates_account_session_and_csrf_cookies(self):
        gateway = _AccountGateway(
            response=ServiceResponse(
                status_code=200,
                body=_SHOP_SPECS,
                set_cookie_headers=(
                    "fes_session=rotated; Path=/; HttpOnly",
                    "XSRF-TOKEN=csrf-rotated; Path=/",
                    "analytics=tracker; Path=/",
                ),
            )
        )

        response = self._run("get", "/panel/shop/specs", gateway)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME].value, "csrf-rotated")
        self.assertNotIn("analytics", response.cookies)

    def test_put_specs_propagates_rotated_session_cookie(self):
        gateway = _AccountGateway(
            response=ServiceResponse(
                status_code=200,
                body=_SHOP_SPECS,
                set_cookie_headers=("fes_session=rotated; Path=/; HttpOnly",),
            )
        )

        response = self._run(
            "put",
            "/panel/shop/specs",
            gateway,
            data=b'{"whatsappPhone":"+5215555555555"}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
