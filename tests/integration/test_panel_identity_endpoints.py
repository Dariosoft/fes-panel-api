import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from common.contracts.account_api import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
)
from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable

_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde.",
}

_FLOWS = (
    ("/panel/identity/register", "register", "register", True),
    ("/panel/identity/login", "login", "login", False),
    ("/panel/identity/verify-email", "verify_email", "verify_email", False),
    ("/panel/identity/verify-email/resend", "resend_verification", "resend_verification", True),
    ("/panel/identity/password/forgot", "forgot_password", "request_password_reset", True),
    ("/panel/identity/password/reset", "reset_password", "reset_password", False),
)


class _FakeIdentityGateway:
    def __init__(
        self,
        response: AccountIdentityResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response or AccountIdentityResponse(status_code=200, body={"ok": True})
        self._error = error
        self.calls: list[tuple[str, AccountIdentityRequest]] = []

    def register(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._call("register", request)

    def login(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._call("login", request)

    def verify_email(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._call("verify_email", request)

    def resend_verification(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        return self._call("resend_verification", request)

    def request_password_reset(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        return self._call("request_password_reset", request)

    def reset_password(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        return self._call("reset_password", request)

    def _call(
        self,
        method_name: str,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        self.calls.append((method_name, request))
        if self._error:
            raise self._error
        return self.response


@override_settings(PANEL_PUBLIC_ORIGIN="https://panel.example.com")
class PanelIdentityEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def _post(self, gateway, path, body=b"{}", content_type="application/json", query="", **kwargs):
        with patch(
            "identity.api.views.panel_identity.build_account_api_gateway",
            return_value=gateway,
        ):
            return self.client.post(
                f"{path}{query}",
                data=body,
                content_type=content_type,
                **kwargs,
            )

    def test_six_routes_work_without_session_and_propagate_status_and_body(self):
        for path, action_name, gateway_method, _has_return_to in _FLOWS:
            with self.subTest(flow=action_name):
                status_code = 201 if action_name == "register" else 200
                response_body = {"flow": action_name}
                gateway = _FakeIdentityGateway(
                    AccountIdentityResponse(status_code=status_code, body=response_body)
                )

                response = self._post(gateway, path, body=b'{"email":"a@b.c"}')

                self.assertEqual(response.status_code, status_code)
                self.assertEqual(response.json(), response_body)
                self.assertEqual(gateway.calls[0][0], gateway_method)
                self.assertEqual(gateway.calls[0][1].content_type, "application/json")

    def test_six_routes_forward_account_cookies_and_csrf_header(self):
        for path, action_name, gateway_method, _has_return_to in _FLOWS:
            with self.subTest(flow=action_name):
                gateway = _FakeIdentityGateway()

                response = self._post(
                    gateway,
                    path,
                    HTTP_COOKIE=(
                        f"{SESSION_COOKIE_NAME}=session-token; "
                        f"{CSRF_COOKIE_NAME}=csrf-token; other=ignored"
                    ),
                    HTTP_X_XSRF_TOKEN="csrf-token",
                )

                self.assertEqual(response.status_code, 200)
                called_name, request = gateway.calls[0]
                self.assertEqual(called_name, gateway_method)
                self.assertEqual(
                    request.context.cookies,
                    (
                        (SESSION_COOKIE_NAME, "session-token"),
                        (CSRF_COOKIE_NAME, "csrf-token"),
                    ),
                )
                self.assertEqual(request.context.csrf_token, "csrf-token")

    def test_rewrites_return_to_only_in_the_three_mail_flows(self):
        original_body = json.dumps(
            {
                "email": "a@b.c",
                "return_to": "/pedidos?page=2",
                "extra": "conservar",
            }
        ).encode("utf-8")
        content_type = "application/json; charset=utf-8"
        for path, action_name, _gateway_method, has_return_to in _FLOWS:
            with self.subTest(flow=action_name):
                gateway = _FakeIdentityGateway()

                response = self._post(
                    gateway,
                    path,
                    body=original_body,
                    content_type=content_type,
                )

                self.assertEqual(response.status_code, 200)
                _name, forwarded = gateway.calls[0]
                self.assertEqual(forwarded.content_type, content_type)
                if has_return_to:
                    self.assertEqual(
                        json.loads(forwarded.body),
                        {
                            "email": "a@b.c",
                            "return_to": "https://panel.example.com/pedidos?page=2",
                            "extra": "conservar",
                        },
                    )
                else:
                    self.assertEqual(forwarded.body, original_body)

    def test_return_to_query_param_is_ignored_on_post(self):
        gateway = _FakeIdentityGateway()
        body = b'{"email":"a@b.c","return_to":"/catalogo"}'

        self._post(
            gateway,
            "/panel/identity/register",
            body=body,
            query="?return_to=https://evil.example/robo",
        )

        self.assertEqual(
            json.loads(gateway.calls[0][1].body)["return_to"],
            "https://panel.example.com/catalogo",
        )

    def test_query_return_to_is_not_used_when_body_has_none(self):
        gateway = _FakeIdentityGateway()
        body = b'{"email":"a@b.c"}'

        self._post(
            gateway,
            "/panel/identity/password/forgot",
            body=body,
            query="?return_to=/desde-query",
        )

        self.assertEqual(
            json.loads(gateway.calls[0][1].body)["return_to"],
            "https://panel.example.com",
        )

    def test_non_json_body_is_forwarded_unchanged_on_mail_flows(self):
        body = b"email=a%40b.c&return_to=%2Fpedidos"
        content_type = "application/x-www-form-urlencoded"
        for path, action_name, _gateway_method, has_return_to in _FLOWS:
            if not has_return_to:
                continue
            with self.subTest(flow=action_name):
                gateway = _FakeIdentityGateway()

                response = self._post(
                    gateway,
                    path,
                    body=body,
                    content_type=content_type,
                )

                self.assertEqual(response.status_code, 200)
                _name, forwarded = gateway.calls[0]
                self.assertEqual(forwarded.body, body)
                self.assertEqual(forwarded.content_type, content_type)

    def test_account_api_error_codes_are_propagated(self):
        cases = (
            ("/panel/identity/register", "register", 409, {"error": "EMAIL_ALREADY_EXISTS"}),
            ("/panel/identity/login", "login", 403, {"error": "EMAIL_NOT_VERIFIED"}),
            ("/panel/identity/login", "login", 401, {"error": "INVALID_CREDENTIALS"}),
            ("/panel/identity/verify-email", "verify_email", 400, {"error": "INVALID_TOKEN"}),
            ("/panel/identity/verify-email", "verify_email", 400, {"error": "EXPIRED_TOKEN"}),
            (
                "/panel/identity/password/forgot",
                "request_password_reset",
                404,
                {"error": "EMAIL_NOT_FOUND"},
            ),
        )
        for path, method_name, status_code, body in cases:
            with self.subTest(flow=method_name, status=status_code, error=body["error"]):
                gateway = _FakeIdentityGateway(
                    AccountIdentityResponse(status_code=status_code, body=body)
                )

                response = self._post(gateway, path)

                self.assertEqual(response.status_code, status_code)
                self.assertEqual(response.json(), body)
                self.assertEqual(gateway.calls[0][0], method_name)
                self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)

    def test_set_cookie_fes_session_and_xsrf_token_are_propagated_with_attributes(self):
        session_cookie = (
            "fes_session=session-token; Path=/; Domain=panel.example.com; Max-Age=3600; "
            "Expires=Wed, 21 Oct 2026 07:28:00 GMT; Secure; HttpOnly; SameSite=Lax"
        )
        csrf_cookie = (
            "XSRF-TOKEN=csrf-token; Path=/; Domain=panel.example.com; Max-Age=3600; "
            "Expires=Wed, 21 Oct 2026 07:28:00 GMT; Secure; SameSite=Lax"
        )
        flows = (
            ("/panel/identity/login", "login"),
            ("/panel/identity/verify-email", "verify_email"),
            ("/panel/identity/password/reset", "reset_password"),
        )
        for path, method_name in flows:
            with self.subTest(flow=method_name):
                gateway = _FakeIdentityGateway(
                    AccountIdentityResponse(
                        status_code=200,
                        body={"ok": True},
                        set_cookie_headers=(session_cookie, csrf_cookie),
                    )
                )

                response = self._post(gateway, path)

                self.assertEqual(response.status_code, 200)
                self.assertIn(SESSION_COOKIE_NAME, response.cookies)
                cookie = response.cookies[SESSION_COOKIE_NAME]
                self.assertEqual(cookie.value, "session-token")
                self.assertEqual(cookie["path"], "/")
                self.assertEqual(cookie["domain"], "panel.example.com")
                self.assertEqual(str(cookie["max-age"]), "3600")
                self.assertEqual(cookie["expires"], "Wed, 21 Oct 2026 07:28:00 GMT")
                self.assertTrue(bool(cookie["secure"]))
                self.assertTrue(bool(cookie["httponly"]))
                self.assertEqual(cookie["samesite"], "Lax")

                self.assertIn(CSRF_COOKIE_NAME, response.cookies)
                csrf = response.cookies[CSRF_COOKIE_NAME]
                self.assertEqual(csrf.value, "csrf-token")
                self.assertEqual(csrf["path"], "/")
                self.assertEqual(csrf["domain"], "panel.example.com")
                self.assertEqual(str(csrf["max-age"]), "3600")
                self.assertTrue(bool(csrf["secure"]))
                self.assertFalse(bool(csrf["httponly"]))
                self.assertEqual(csrf["samesite"], "Lax")

    def test_set_cookie_ignores_cookies_other_than_account_cookies(self):
        gateway = _FakeIdentityGateway(
            AccountIdentityResponse(
                status_code=200,
                body={"ok": True},
                set_cookie_headers=("analytics=tracker; Path=/",),
            )
        )

        response = self._post(gateway, "/panel/identity/login")

        self.assertNotIn("analytics", response.cookies)
        self.assertNotIn("Set-Cookie", response.headers)

    def test_set_cookie_is_not_added_when_account_api_does_not_send_it(self):
        for path, action_name, _gateway_method, _has_return_to in _FLOWS:
            with self.subTest(flow=action_name):
                gateway = _FakeIdentityGateway(
                    AccountIdentityResponse(status_code=200, body={"ok": True})
                )

                response = self._post(gateway, path)

                self.assertEqual(response.status_code, 200)
                self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
                self.assertNotIn(CSRF_COOKIE_NAME, response.cookies)
                self.assertNotIn("Set-Cookie", response.headers)

    def test_account_api_unavailable_returns_503_for_all_flows(self):
        for path, action_name, _gateway_method, _has_return_to in _FLOWS:
            with self.subTest(flow=action_name):
                gateway = _FakeIdentityGateway(error=AccountApiUnavailable())

                response = self._post(gateway, path)

                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), _UNAVAILABLE_BODY)
                self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)

    def test_unexpected_gateway_failure_returns_503(self):
        gateway = _FakeIdentityGateway(error=RuntimeError("boom"))

        response = self._post(gateway, "/panel/identity/login")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), _UNAVAILABLE_BODY)
