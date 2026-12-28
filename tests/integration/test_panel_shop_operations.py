import json
from pathlib import Path
from unittest.mock import patch

from django.apps import apps
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from common.contracts.account_api import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
)
from common.dtos import ServiceResponse
from common.errors import AccountApiUnavailable


class _ShopGateway:
    def __init__(self, response=None, error=None):
        self._response = response or ServiceResponse(status_code=200, body={"ok": True})
        self._error = error
        self.calls: list[tuple] = []

    def get_shop(self, context):
        self.calls.append(("get_shop", context))
        if self._error:
            raise self._error
        return self._response

    def save_shop(self, context, body, content_type):
        self.calls.append(("save_shop", context, body, content_type))
        if self._error:
            raise self._error
        return self._response


class PanelShopOperationTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def _run(self, method, path, gateway, **kwargs):
        with patch(
            "shops.api.views.panel_shop.build_account_api_gateway",
            lambda: gateway,
        ):
            return getattr(self.client, method)(path, **kwargs)

    def test_get_shop_retransmits_body_and_forwards_cookie(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        body = {"name": "Mi tienda", "description": None}
        gateway = _ShopGateway(response=ServiceResponse(status_code=200, body=body))

        response = self._run("get", "/panel/shop", gateway)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), body)
        self.assertEqual(len(gateway.calls), 1)
        self.assertEqual(gateway.calls[0][0], "get_shop")
        self.assertEqual(gateway.calls[0][1].cookie_value(SESSION_COOKIE_NAME), "tok")

    def test_get_shop_forwards_both_cookies_and_csrf_header(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        self.client.cookies[CSRF_COOKIE_NAME] = "csrf"
        gateway = _ShopGateway()

        self._run(
            "get",
            "/panel/shop",
            gateway,
            HTTP_X_XSRF_TOKEN="csrf",
        )

        context = gateway.calls[0][1]
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(context.cookie_value(CSRF_COOKIE_NAME), "csrf")
        self.assertEqual(context.csrf_token, "csrf")

    def test_get_shop_propagates_not_found(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        gateway = _ShopGateway(
            response=ServiceResponse(status_code=404, body={"error": "sin_tienda"})
        )

        response = self._run("get", "/panel/shop", gateway)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "sin_tienda"})

    def test_get_shop_without_session_propagates_unauthorized(self):
        gateway = _ShopGateway(
            response=ServiceResponse(status_code=401, body={"error": "no_autenticado"})
        )

        response = self._run("get", "/panel/shop", gateway)

        self.assertEqual(response.status_code, 401)
        context = gateway.calls[0][1]
        self.assertIsNone(context.cookie_value(SESSION_COOKIE_NAME))
        self.assertIsNone(context.csrf_token)

    def test_put_shop_forwards_body_and_content_type(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        payload = {"name": "Mi tienda", "description": "Hola"}
        body = json.dumps(payload).encode("utf-8")
        gateway = _ShopGateway(response=ServiceResponse(status_code=200, body=payload))

        response = self._run(
            "put",
            "/panel/shop",
            gateway,
            data=body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)
        method, context, forwarded_body, content_type = gateway.calls[0]
        self.assertEqual(method, "save_shop")
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(forwarded_body, body)
        self.assertEqual(content_type, "application/json")

    def test_put_shop_forwards_both_cookies_and_csrf_header(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        self.client.cookies[CSRF_COOKIE_NAME] = "csrf"
        gateway = _ShopGateway()

        self._run(
            "put",
            "/panel/shop",
            gateway,
            data={"name": "Mi tienda"},
            format="json",
            HTTP_X_XSRF_TOKEN="csrf",
        )

        context = gateway.calls[0][1]
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(context.cookie_value(CSRF_COOKIE_NAME), "csrf")
        self.assertEqual(context.csrf_token, "csrf")

    def test_put_shop_propagates_validation_rejection(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        body = {"error": "datos_invalidos", "message": "El nombre es obligatorio."}
        gateway = _ShopGateway(response=ServiceResponse(status_code=422, body=body))

        response = self._run(
            "put",
            "/panel/shop",
            gateway,
            data={"name": ""},
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), body)

    def test_put_shop_without_session_propagates_unauthorized(self):
        gateway = _ShopGateway(
            response=ServiceResponse(status_code=401, body={"error": "no_autenticado"})
        )

        response = self._run(
            "put",
            "/panel/shop",
            gateway,
            data={"name": "Mi tienda"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertIsNone(gateway.calls[0][1].cookie_value(SESSION_COOKIE_NAME))

    def test_get_shop_propagates_account_set_cookie_headers(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        gateway = _ShopGateway(
            response=ServiceResponse(
                status_code=200,
                body={"name": "Mi tienda"},
                set_cookie_headers=(
                    "fes_session=rotated; Path=/; HttpOnly",
                    "XSRF-TOKEN=csrf-rotated; Path=/",
                ),
            )
        )

        response = self._run("get", "/panel/shop", gateway)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME].value, "csrf-rotated")

    def test_put_shop_propagates_account_set_cookie_headers(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        gateway = _ShopGateway(
            response=ServiceResponse(
                status_code=200,
                body={"name": "Mi tienda"},
                set_cookie_headers=(
                    "fes_session=rotated; Path=/; HttpOnly",
                    "XSRF-TOKEN=csrf-rotated; Path=/",
                ),
            )
        )

        response = self._run(
            "put",
            "/panel/shop",
            gateway,
            data={"name": "Mi tienda"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME].value, "csrf-rotated")

    def test_shop_view_keeps_unavailable_body_and_cookie(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        gateway = _ShopGateway(error=AccountApiUnavailable())

        response = self._run("get", "/panel/shop", gateway)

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

    def test_put_shop_unavailable_returns_503_and_keeps_cookie(self):
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        gateway = _ShopGateway(error=AccountApiUnavailable())

        response = self._run(
            "put",
            "/panel/shop",
            gateway,
            data={"name": "Mi tienda"},
            format="json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "servicio_no_disponible")
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_shops_app_has_no_models_or_migrations(self):
        shops_app = apps.get_app_config("shops")

        self.assertEqual(list(shops_app.get_models()), [])
        self.assertFalse((Path(shops_app.path) / "migrations").exists())
