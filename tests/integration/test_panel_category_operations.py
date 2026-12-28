from pathlib import Path
from unittest.mock import patch

from django.apps import apps
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from common.contracts.account_api import SESSION_COOKIE_NAME
from common.dtos import AccountRequestContext, AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable, CatalogApiUnavailable


class _SessionGateway:
    def __init__(self, authenticated=True, error=None):
        self._authenticated = authenticated
        self._error = error
        self.last_cookie = None

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        self.last_cookie = context.cookie_value(SESSION_COOKIE_NAME)
        if self._error:
            raise self._error
        if not self._authenticated:
            return AccountSession(200, {}, False, None)
        return AccountSession(200, {}, True, "acc-session")


class _CatalogGateway:
    def __init__(self, response: ServiceResponse | None = None, error: Exception | None = None):
        self._response = response or ServiceResponse(status_code=200, body={"items": []})
        self._error = error
        self.calls: list[tuple] = []

    def _record(self, name, *args):
        self.calls.append((name, *args))
        if self._error:
            raise self._error
        return self._response

    def list_categories(self, owner_account_id):
        return self._record("list_categories", owner_account_id)

    def persist_categories(self, owner_account_id, body, content_type):
        return self._record("persist_categories", owner_account_id, body, content_type)


class PanelCategoryOperationTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"

    def _run(self, method, path, catalog, session=None, **kwargs):
        session = session or _SessionGateway()
        with patch.multiple(
            "categories.api.panel_session",
            build_account_api_gateway=lambda: session,
            build_catalog_api_gateway=lambda: catalog,
        ):
            return getattr(self.client, method)(path, **kwargs)

    def test_list_categories_forwards_session_owner(self):
        catalog = _CatalogGateway(
            response=ServiceResponse(status_code=200, body={"items": [{"id": "c1"}]})
        )

        response = self._run("get", "/panel/categories", catalog)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"items": [{"id": "c1"}]})
        self.assertEqual(catalog.calls, [("list_categories", "acc-session")])

    def test_persist_categories_forwards_owner_body_and_content_type(self):
        catalog = _CatalogGateway(
            response=ServiceResponse(status_code=200, body=[{"id": "c1", "order": 1}])
        )
        raw_body = b'[{"id":"c1","name":"Ropa","order":1}]'

        response = self._run(
            "put",
            "/panel/categories/persist",
            catalog,
            data=raw_body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{"id": "c1", "order": 1}])
        self.assertEqual(
            catalog.calls,
            [("persist_categories", "acc-session", raw_body, "application/json")],
        )

    def test_catalog_client_error_is_propagated(self):
        catalog = _CatalogGateway(
            response=ServiceResponse(
                status_code=409,
                body={"error": "conflicto_de_categoria", "message": "No existe."},
            )
        )

        response = self._run(
            "put",
            "/panel/categories/persist",
            catalog,
            data=b"[]",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json(),
            {"error": "conflicto_de_categoria", "message": "No existe."},
        )

    def test_catalog_unavailable_is_503_and_keeps_cookie(self):
        catalog = _CatalogGateway(error=CatalogApiUnavailable())

        response = self._run("get", "/panel/categories", catalog)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "servicio_no_disponible")
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_missing_or_anonymous_session_is_401_without_catalog_call(self):
        catalog = _CatalogGateway()
        session = _SessionGateway(authenticated=False)

        anonymous_response = self._run("get", "/panel/categories", catalog, session=session)
        self.client.cookies.pop(SESSION_COOKIE_NAME)
        missing_response = self._run("get", "/panel/categories", catalog, session=session)

        self.assertEqual(anonymous_response.status_code, 401)
        self.assertEqual(anonymous_response.json()["error"], "no_autenticado")
        self.assertEqual(missing_response.status_code, 401)
        self.assertEqual(missing_response.json()["error"], "no_autenticado")
        self.assertEqual(catalog.calls, [])

    def test_accounts_unavailable_is_503_without_catalog_call(self):
        catalog = _CatalogGateway()
        session = _SessionGateway(error=AccountApiUnavailable())

        response = self._run("get", "/panel/categories", catalog, session=session)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"], "servicio_no_disponible")
        self.assertEqual(catalog.calls, [])

    @override_settings(
        PANEL_PUBLIC_ORIGIN="https://panel.example.com",
        CORS_ALLOWED_ORIGINS=["https://panel.example.com"],
        CORS_ALLOW_CREDENTIALS=True,
    )
    def test_cors_preflight_allows_panel_origin_with_credentials(self):
        response = self.client.options(
            "/panel/categories/persist",
            HTTP_ORIGIN="https://panel.example.com",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="PUT",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], "https://panel.example.com")
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")

    def test_health_live_and_ready_still_respond(self):
        live_response = self.client.get("/health/live")
        ready_response = self.client.get("/health/ready")

        self.assertEqual(live_response.status_code, 200)
        self.assertEqual(live_response.json(), {"status": "live"})
        self.assertEqual(ready_response.status_code, 200)

    def test_categories_has_no_model_or_migration(self):
        categories_app = apps.get_app_config("categories")

        self.assertEqual(list(categories_app.get_models()), [])
        self.assertFalse((Path(categories_app.path) / "migrations").exists())
