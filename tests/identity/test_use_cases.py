import json
import unittest
from urllib.parse import parse_qs, urlparse

from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
    AccountSession,
)
from common.errors import AccountApiUnavailable
from identity.navigation import build_google_login_redirect_url
from identity.use_cases import (
    login_account,
    logout_panel_session,
    register_account,
    request_password_reset,
    resend_verification_email,
    reset_password,
    resolve_panel_session,
    verify_email,
)
from identity.use_cases.identity_request_body import with_panel_return_to


class BuildGoogleLoginRedirectTests(unittest.TestCase):
    def test_return_to_is_panel_public_origin(self):
        url = build_google_login_redirect_url(
            "http://account-api.internal:8080/",
            "https://panel.example.com",
        )
        parsed = urlparse(url)
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.netloc, "account-api.internal:8080")
        self.assertEqual(parsed.path, "/accounts/login/google")
        self.assertEqual(parse_qs(parsed.query)["return_to"], ["https://panel.example.com"])

    def test_return_to_appends_the_requested_path(self):
        url = build_google_login_redirect_url(
            "http://account-api.internal:8080/",
            "https://panel.example.com",
            "/catalog?page=1",
        )
        parsed = urlparse(url)
        self.assertEqual(
            parse_qs(parsed.query)["return_to"],
            ["https://panel.example.com/catalog?page=1"],
        )

    def test_unsafe_return_to_falls_back_to_the_origin(self):
        for unsafe in ("//evil.example", "https://evil.example/catalog", "catalog"):
            url = build_google_login_redirect_url(
                "http://account-api.internal:8080",
                "https://panel.example.com",
                unsafe,
            )
            parsed = urlparse(url)
            self.assertEqual(
                parse_qs(parsed.query)["return_to"],
                ["https://panel.example.com"],
            )


class WithPanelReturnToTests(unittest.TestCase):
    origin = "https://panel.example.com"

    def test_rewrites_only_return_to_and_keeps_other_fields_and_content_type(self):
        body = json.dumps(
            {"email": "a@b.c", "password": "secret", "return_to": "/catalog?page=2"}
        ).encode("utf-8")
        content_type = "application/json; charset=utf-8"

        forwarded_body, forwarded_content_type = with_panel_return_to(
            body,
            content_type,
            "https://panel.example.com/",
        )

        self.assertEqual(forwarded_content_type, content_type)
        self.assertEqual(
            json.loads(forwarded_body),
            {
                "email": "a@b.c",
                "password": "secret",
                "return_to": "https://panel.example.com/catalog?page=2",
            },
        )

    def test_missing_return_to_uses_public_origin(self):
        body = b'{"email":"a@b.c"}'

        forwarded_body, _ = with_panel_return_to(body, "application/json", self.origin)

        self.assertEqual(
            json.loads(forwarded_body)["return_to"],
            "https://panel.example.com",
        )

    def test_unsafe_return_to_values_use_public_origin(self):
        for unsafe in (
            "https://evil.example/catalog",
            "//evil.example/catalog",
            "catalog",
            "",
            123,
        ):
            with self.subTest(return_to=unsafe):
                body = json.dumps({"return_to": unsafe}).encode("utf-8")

                forwarded_body, _ = with_panel_return_to(
                    body,
                    "application/json",
                    self.origin,
                )

                self.assertEqual(
                    json.loads(forwarded_body)["return_to"],
                    "https://panel.example.com",
                )

    def test_detects_json_content_type_with_parameters_and_case(self):
        body = b'{"email":"a@b.c","return_to":"/pedidos"}'

        forwarded_body, forwarded_content_type = with_panel_return_to(
            body,
            "Application/JSON ; charset=UTF-8",
            self.origin,
        )

        self.assertEqual(forwarded_content_type, "Application/JSON ; charset=UTF-8")
        self.assertEqual(
            json.loads(forwarded_body)["return_to"],
            "https://panel.example.com/pedidos",
        )

    def test_non_object_or_invalid_json_is_forwarded_unchanged(self):
        for raw in (b'["/catalog"]', b'"text"', b"123", b"not-json"):
            with self.subTest(body=raw):
                forwarded_body, forwarded_content_type = with_panel_return_to(
                    raw,
                    "application/json",
                    self.origin,
                )

                self.assertEqual(forwarded_body, raw)
                self.assertEqual(forwarded_content_type, "application/json")

    def test_non_json_content_type_is_forwarded_unchanged(self):
        body = b'{"email":"a@b.c","return_to":"/pedidos"}'
        for content_type in (None, "text/plain", "application/x-www-form-urlencoded"):
            with self.subTest(content_type=content_type):
                forwarded_body, forwarded_content_type = with_panel_return_to(
                    body,
                    content_type,
                    self.origin,
                )

                self.assertEqual(forwarded_body, body)
                self.assertEqual(forwarded_content_type, content_type)


class _IdentityGateway:
    def __init__(
        self,
        response: AccountIdentityResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response or AccountIdentityResponse(
            status_code=200,
            body={"ok": True},
        )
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


class IdentityUseCaseTests(unittest.TestCase):
    origin = "https://panel.example.com"
    context = AccountRequestContext(
        cookies=(("fes_session", "session-token"), ("XSRF-TOKEN", "csrf-token")),
        csrf_token="csrf-token",
    )
    flows_with_return_to = (
        (register_account, "register"),
        (resend_verification_email, "resend_verification"),
        (request_password_reset, "request_password_reset"),
    )
    flows_without_return_to = (
        (login_account, "login"),
        (verify_email, "verify_email"),
        (reset_password, "reset_password"),
    )

    def test_flows_with_return_to_rewrite_body_and_delegate(self):
        body = json.dumps({"email": "a@b.c", "return_to": "/pedidos"}).encode("utf-8")
        request = AccountIdentityRequest(body, "application/json", self.context)
        for use_case, method_name in self.flows_with_return_to:
            with self.subTest(flow=method_name):
                gateway = _IdentityGateway()

                result = use_case(gateway, request, self.origin)

                self.assertIs(result, gateway.response)
                self.assertEqual(len(gateway.calls), 1)
                called_name, forwarded_request = gateway.calls[0]
                self.assertEqual(called_name, method_name)
                self.assertEqual(forwarded_request.content_type, "application/json")
                self.assertIs(forwarded_request.context, self.context)
                self.assertEqual(
                    json.loads(forwarded_request.body),
                    {"email": "a@b.c", "return_to": "https://panel.example.com/pedidos"},
                )

    def test_flows_with_return_to_keep_non_json_body_intact(self):
        body = b"email=a%40b.c"
        content_type = "application/x-www-form-urlencoded"
        request = AccountIdentityRequest(body, content_type, self.context)
        for use_case, method_name in self.flows_with_return_to:
            with self.subTest(flow=method_name):
                gateway = _IdentityGateway()

                use_case(gateway, request, self.origin)

                self.assertEqual(gateway.calls, [(method_name, request)])

    def test_flows_without_return_to_forward_body_intact(self):
        body = b'{"email":"a@b.c","password":"secret","return_to":"/sin-reescribir"}'
        content_type = "application/json"
        request = AccountIdentityRequest(body, content_type, self.context)
        for use_case, method_name in self.flows_without_return_to:
            with self.subTest(flow=method_name):
                gateway = _IdentityGateway()

                result = use_case(gateway, request)

                self.assertIs(result, gateway.response)
                self.assertEqual(gateway.calls, [(method_name, request)])

    def test_all_flows_propagate_account_api_unavailable(self):
        error = AccountApiUnavailable("down")
        request = AccountIdentityRequest(b"{}", "application/json", self.context)
        for use_case, method_name in self.flows_with_return_to:
            with (
                self.subTest(flow=method_name),
                self.assertRaises(AccountApiUnavailable),
            ):
                use_case(_IdentityGateway(error=error), request, self.origin)
        for use_case, method_name in self.flows_without_return_to:
            with (
                self.subTest(flow=method_name),
                self.assertRaises(AccountApiUnavailable),
            ):
                use_case(_IdentityGateway(error=error), request)

    def test_all_flows_translate_unexpected_failures(self):
        error = RuntimeError("boom")
        request = AccountIdentityRequest(b"{}", "application/json", self.context)
        for use_case, method_name in self.flows_with_return_to:
            with (
                self.subTest(flow=method_name),
                self.assertRaises(AccountApiUnavailable) as context,
            ):
                use_case(_IdentityGateway(error=error), request, self.origin)
            self.assertIs(context.exception.__cause__, error)
        for use_case, method_name in self.flows_without_return_to:
            with (
                self.subTest(flow=method_name),
                self.assertRaises(AccountApiUnavailable) as context,
            ):
                use_case(_IdentityGateway(error=error), request)
            self.assertIs(context.exception.__cause__, error)


class ResolvePanelSessionTests(unittest.TestCase):
    def test_success_propagates_payload(self):
        payload = AccountSession(
            status_code=200,
            body={"authenticated": True, "id": "u1", "email": "a@b.c", "name": "A"},
            authenticated=True,
            account_id="u1",
        )

        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                self.context = context
                return payload

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                raise AssertionError("logout should not be called")

        gateway = Gateway()
        context = AccountRequestContext(
            cookies=(("fes_session", "cookie-value"), ("XSRF-TOKEN", "csrf")),
            csrf_token="csrf",
        )
        result = resolve_panel_session(gateway, context)
        self.assertIs(result, payload)
        self.assertIs(gateway.context, context)

    def test_anonymous_payload_propagated_unchanged(self):
        payload = AccountSession(200, {"authenticated": False}, False, None)

        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                return payload

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                raise AssertionError("logout should not be called")

        result = resolve_panel_session(Gateway(), AccountRequestContext())
        self.assertEqual(result.body, {"authenticated": False})

    def test_infrastructure_failure_becomes_unavailable(self):
        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                raise TimeoutError("boom")

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                raise AssertionError("logout should not be called")

        with self.assertRaises(AccountApiUnavailable):
            resolve_panel_session(Gateway(), AccountRequestContext.from_session("x"))


class LogoutPanelSessionTests(unittest.TestCase):
    def test_success_propagates_set_cookie_headers(self):
        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                raise AssertionError("get_session should not be called")

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                return AccountLogout(
                    status_code=200,
                    body={"authenticated": False},
                    had_active_session=True,
                    set_cookie_headers=("fes_session=; Max-Age=0; Path=/",),
                )

        result = logout_panel_session(
            Gateway(),
            AccountRequestContext.from_session("cookie"),
        )
        self.assertEqual(result.set_cookie_headers, ("fes_session=; Max-Age=0; Path=/",))
        self.assertEqual(result.body, {"authenticated": False})

    def test_no_session_propagates_unchanged(self):
        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                raise AssertionError("get_session should not be called")

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                return AccountLogout(
                    status_code=200,
                    body={"authenticated": False},
                    had_active_session=False,
                )

        result = logout_panel_session(Gateway(), AccountRequestContext())
        self.assertEqual(result.set_cookie_headers, ())
        self.assertFalse(result.body["authenticated"])

    def test_failure_propagates_unavailable(self):
        class Gateway:
            def get_session(self, context: AccountRequestContext) -> AccountSession:
                raise AssertionError("get_session should not be called")

            def logout(self, context: AccountRequestContext) -> AccountLogout:
                raise AccountApiUnavailable("down")

        with self.assertRaises(AccountApiUnavailable):
            logout_panel_session(
                Gateway(),
                AccountRequestContext.from_session("cookie"),
            )
