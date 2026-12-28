from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from common.contracts.account_api import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
)
from common.dtos import AccountLogout, AccountRequestContext, AccountSession
from common.errors import AccountApiUnavailable
from common.health.views import live, ready


class _FakeGateway:
    def __init__(
        self,
        session_payload=None,
        logout_result=None,
        session_error=None,
        logout_error=None,
    ):
        self.session_payload = session_payload
        self.logout_result = logout_result
        self.session_error = session_error
        self.logout_error = logout_error
        self.last_session_context = None
        self.last_logout_context = None

    def get_session(self, context: AccountRequestContext):
        self.last_session_context = context
        if self.session_error:
            raise self.session_error
        return self.session_payload

    def logout(self, context: AccountRequestContext):
        self.last_logout_context = context
        if self.logout_error:
            raise self.logout_error
        return self.logout_result


@override_settings(
    ACCOUNT_API_BASE_URL="http://account-api.test:8080",
    ACCOUNTS_PUBLIC_BASE_URL="http://account-api.test:8080",
    PANEL_PUBLIC_ORIGIN="https://panel.example.com",
)
class PanelIdentityEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_google_login_redirects_with_return_to(self):
        response = self.client.get("/panel/identity/login/google")
        self.assertIn(response.status_code, (302, 303))
        location = response["Location"]
        parsed = urlparse(location)
        self.assertEqual(parsed.netloc, "account-api.test:8080")
        self.assertEqual(parsed.path, "/accounts/login/google")
        self.assertEqual(parse_qs(parsed.query)["return_to"], ["https://panel.example.com"])

    def test_google_login_forwards_the_current_path(self):
        response = self.client.get("/panel/identity/login/google", {"return_to": "/catalog"})
        parsed = urlparse(response["Location"])
        self.assertEqual(
            parse_qs(parsed.query)["return_to"],
            ["https://panel.example.com/catalog"],
        )

    @override_settings(
        ACCOUNT_API_BASE_URL="http://account-api.apps.svc.cluster.local:8080",
        ACCOUNTS_PUBLIC_BASE_URL="https://api.example.com",
        PANEL_PUBLIC_ORIGIN="https://panel.example.com",
    )
    def test_google_login_redirects_the_browser_to_the_public_api(self):
        response = self.client.get("/panel/identity/login/google")
        parsed = urlparse(response["Location"])
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "api.example.com")
        self.assertEqual(parsed.path, "/accounts/login/google")

    def test_session_proxies_payload_and_forwards_account_cookies(self):
        payload = AccountSession(
            status_code=200,
            body={"authenticated": True, "id": "1", "email": "a@b.c", "name": "A"},
            authenticated=True,
            account_id="1",
        )
        gateway = _FakeGateway(session_payload=payload)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            self.client.cookies[SESSION_COOKIE_NAME] = "tok"
            self.client.cookies[CSRF_COOKIE_NAME] = "csrf"
            response = self.client.get("/panel/identity/session")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload.body)
        self.assertEqual(
            gateway.last_session_context.cookies,
            (
                (SESSION_COOKIE_NAME, "tok"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
        )

    def test_session_propagates_rotated_cookies(self):
        session_cookie = (
            "fes_session=rotated; Path=/; Domain=panel.example.com; HttpOnly; Secure; SameSite=Lax"
        )
        csrf_cookie = (
            "XSRF-TOKEN=rotated-csrf; Path=/; Domain=panel.example.com; Secure; SameSite=Lax"
        )
        payload = AccountSession(
            status_code=200,
            body={"authenticated": True, "id": "1"},
            authenticated=True,
            account_id="1",
            set_cookie_headers=(session_cookie, csrf_cookie),
        )
        gateway = _FakeGateway(session_payload=payload)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            response = self.client.get("/panel/identity/session")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME]["domain"], "panel.example.com")
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME].value, "rotated-csrf")
        self.assertFalse(bool(response.cookies[CSRF_COOKIE_NAME]["httponly"]))

    def test_session_anonymous(self):
        payload = AccountSession(200, {"authenticated": False}, False, None)
        gateway = _FakeGateway(session_payload=payload)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            response = self.client.get("/panel/identity/session")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"authenticated": False})
        self.assertNotIn("Set-Cookie", response.headers)

    def test_session_unavailable_is_503_distinct_shape(self):
        gateway = _FakeGateway(session_error=AccountApiUnavailable())
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            response = self.client.get("/panel/identity/session")
        self.assertEqual(response.status_code, 503)
        body = response.json()
        self.assertNotEqual(body, {"authenticated": False})
        self.assertIn("message", body)

    def test_logout_clears_cookies_and_forwards_csrf(self):
        result = AccountLogout(
            status_code=200,
            body={"authenticated": False},
            had_active_session=True,
        )
        gateway = _FakeGateway(logout_result=result)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            self.client.cookies[SESSION_COOKIE_NAME] = "tok"
            self.client.cookies[CSRF_COOKIE_NAME] = "csrf"
            response = self.client.delete(
                "/panel/identity/session",
                HTTP_X_XSRF_TOKEN="csrf",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"authenticated": False})
        self.assertEqual(
            gateway.last_logout_context.cookies,
            (
                (SESSION_COOKIE_NAME, "tok"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
        )
        self.assertEqual(gateway.last_logout_context.csrf_token, "csrf")
        self.assertIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME]["max-age"], 0)
        self.assertIn(CSRF_COOKIE_NAME, response.cookies)
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME]["max-age"], 0)
        self.assertFalse(bool(response.cookies[CSRF_COOKIE_NAME]["httponly"]))

    def test_logout_propagates_account_api_cleared_cookies_without_duplicates(self):
        session_cookie = (
            "fes_session=; Max-Age=0; Path=/; Domain=panel.example.com; "
            "Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; HttpOnly; SameSite=Lax"
        )
        csrf_cookie = (
            "XSRF-TOKEN=; Max-Age=0; Path=/; Domain=panel.example.com; "
            "Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; SameSite=Lax"
        )
        result = AccountLogout(
            status_code=200,
            body={"authenticated": False},
            had_active_session=True,
            set_cookie_headers=(session_cookie, csrf_cookie),
        )
        gateway = _FakeGateway(logout_result=result)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            response = self.client.delete("/panel/identity/session")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME]["domain"], "panel.example.com")
        self.assertTrue(bool(response.cookies[SESSION_COOKIE_NAME]["secure"]))
        self.assertTrue(bool(response.cookies[SESSION_COOKIE_NAME]["httponly"]))
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME]["domain"], "panel.example.com")
        self.assertTrue(bool(response.cookies[CSRF_COOKIE_NAME]["secure"]))

    def test_logout_without_session_clears_cookies(self):
        result = AccountLogout(
            status_code=200,
            body={"authenticated": False},
            had_active_session=False,
        )
        gateway = _FakeGateway(logout_result=result)
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            response = self.client.delete("/panel/identity/session")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["authenticated"])
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME]["max-age"], 0)
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME]["max-age"], 0)

    def test_logout_unavailable_keeps_cookie(self):
        gateway = _FakeGateway(logout_error=AccountApiUnavailable())
        with patch(
            "identity.api.views.panel_session.build_account_api_gateway", return_value=gateway
        ):
            self.client.cookies[SESSION_COOKIE_NAME] = "tok"
            response = self.client.delete("/panel/identity/session")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertNotEqual(response.json(), {"authenticated": False})

    def test_existing_routes_resolve(self):
        from django.urls import resolve

        self.assertEqual(resolve("/health/live").func, live)
        self.assertEqual(resolve("/health/ready").func, ready)
