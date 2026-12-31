import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from common.contracts.account_api import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME,
)
from common.dtos import AccountIdentityRequest, AccountRequestContext
from common.errors import AccountApiUnavailable
from common.http import JsonHttpResponse, JsonRequest
from common.infrastructure.clients import AccountApiClient


class _Handler(BaseHTTPRequestHandler):
    responses: dict[str, tuple[int, dict]] = {}
    last_method: str | None = None
    last_cookie: str | None = None
    last_csrf_token: str | None = None
    last_path: str | None = None
    last_body: bytes = b""
    last_content_type: str | None = None
    set_cookie_headers: list[str] = []

    def log_message(self, *args) -> None:
        return

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def _handle(self, method: str) -> None:
        _Handler.last_method = method
        _Handler.last_cookie = self.headers.get("Cookie")
        _Handler.last_csrf_token = self.headers.get(CSRF_HEADER_NAME)
        _Handler.last_path = self.path
        _Handler.last_content_type = self.headers.get("Content-Type")
        length = int(self.headers.get("Content-Length") or 0)
        _Handler.last_body = self.rfile.read(length) if length else b""
        key = f"{method} {self.path}"
        status, body = _Handler.responses.get(key, (200, {"authenticated": False}))
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for cookie in _Handler.set_cookie_headers:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)


class AccountApiClientTests(unittest.TestCase):
    def setUp(self):
        _Handler.responses = {}
        _Handler.last_method = None
        _Handler.last_cookie = None
        _Handler.last_csrf_token = None
        _Handler.last_path = None
        _Handler.last_body = b""
        _Handler.last_content_type = None
        _Handler.set_cookie_headers = []
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = AccountApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=2)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_get_session_forwards_cookie_and_base_url(self):
        body = {"authenticated": True, "id": "1", "email": "a@b.c", "name": "A"}
        _Handler.responses["GET /accounts/session"] = (200, body)
        result = self.client.get_session(AccountRequestContext.from_session("abc"))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, body)
        self.assertTrue(result.authenticated)
        self.assertEqual(result.account_id, "1")
        self.assertEqual(_Handler.last_path, "/accounts/session")
        self.assertEqual(_Handler.last_cookie, f"{SESSION_COOKIE_NAME}=abc")

    def test_get_session_forwards_account_cookies_and_propagates_set_cookie(self):
        _Handler.responses["GET /accounts/session"] = (200, {"authenticated": True})
        _Handler.set_cookie_headers = [
            "fes_session=rotated; Path=/; HttpOnly",
            "XSRF-TOKEN=csrf-rotated; Path=/",
            "analytics=tracker; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "abc"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.get_session(context)

        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=abc; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=rotated; Path=/; HttpOnly",
                "XSRF-TOKEN=csrf-rotated; Path=/",
            ),
        )

    def test_logout_forwards_cookie(self):
        _Handler.responses["POST /accounts/logout"] = (200, {"authenticated": False})
        result = self.client.logout(AccountRequestContext.from_session("tok"))
        self.assertEqual(result.body, {"authenticated": False})
        self.assertEqual(_Handler.last_path, "/accounts/logout")
        self.assertEqual(_Handler.last_cookie, f"{SESSION_COOKIE_NAME}=tok")

    def test_logout_forwards_csrf_and_propagates_set_cookie(self):
        _Handler.responses["POST /accounts/logout"] = (200, {"authenticated": False})
        _Handler.set_cookie_headers = [
            "fes_session=; Max-Age=0; Path=/; HttpOnly",
            "XSRF-TOKEN=; Max-Age=0; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "tok"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.logout(context)

        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=tok; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=; Max-Age=0; Path=/; HttpOnly",
                "XSRF-TOKEN=; Max-Age=0; Path=/",
            ),
        )

    def test_numeric_account_id_is_normalized_to_string(self):
        _Handler.responses["GET /accounts/session"] = (200, {"authenticated": True, "id": 9})

        result = self.client.get_session(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.account_id, "9")

    def test_anonymous_session_omits_cookie_and_account(self):
        result = self.client.get_session(AccountRequestContext())

        self.assertFalse(result.authenticated)
        self.assertIsNone(result.account_id)
        self.assertIsNone(_Handler.last_cookie)
        self.assertIsNone(_Handler.last_csrf_token)

    def test_server_error_maps_to_unavailable(self):
        _Handler.responses["GET /accounts/session"] = (503, {"error": "down"})
        with self.assertRaises(AccountApiUnavailable):
            self.client.get_session(AccountRequestContext.from_session("x"))

    def test_connection_failure_maps_to_unavailable(self):
        self.server.shutdown()
        broken = AccountApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=0.5)
        with self.assertRaises(AccountApiUnavailable):
            broken.get_session(AccountRequestContext.from_session("x"))

    def test_get_shop_forwards_cookie_and_path(self):
        body = {"name": "Mi tienda", "description": None}
        _Handler.responses["GET /accounts/shop"] = (200, body)

        result = self.client.get_shop(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, body)
        self.assertEqual(result.set_cookie_headers, ())
        self.assertEqual(_Handler.last_path, "/accounts/shop")
        self.assertEqual(_Handler.last_cookie, f"{SESSION_COOKIE_NAME}=abc")

    def test_save_shop_forwards_cookie_body_and_content_type(self):
        body = b'{"name":"Mi tienda","description":"Hola"}'
        response_body = {"name": "Mi tienda", "description": "Hola"}
        _Handler.responses["PUT /accounts/shop"] = (200, response_body)

        result = self.client.save_shop(
            AccountRequestContext.from_session("tok"),
            body,
            "application/json",
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, response_body)
        self.assertEqual(result.set_cookie_headers, ())
        self.assertEqual(_Handler.last_path, "/accounts/shop")
        self.assertEqual(_Handler.last_cookie, f"{SESSION_COOKIE_NAME}=tok")
        self.assertEqual(_Handler.last_body, body)
        self.assertEqual(_Handler.last_content_type, "application/json")

    def test_get_shop_forwards_account_cookies_csrf_and_propagates_set_cookie(self):
        _Handler.responses["GET /accounts/shop"] = (200, {"name": "Mi tienda"})
        _Handler.set_cookie_headers = [
            "fes_session=rotated; Path=/; HttpOnly",
            "XSRF-TOKEN=csrf-rotated; Path=/",
            "analytics=tracker; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "abc"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.get_shop(context)

        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=abc; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=rotated; Path=/; HttpOnly",
                "XSRF-TOKEN=csrf-rotated; Path=/",
            ),
        )

    def test_save_shop_forwards_account_cookies_csrf_and_propagates_set_cookie(self):
        _Handler.responses["PUT /accounts/shop"] = (200, {"name": "Mi tienda"})
        _Handler.set_cookie_headers = [
            "fes_session=rotated; Path=/; HttpOnly",
            "XSRF-TOKEN=csrf-rotated; Path=/",
            "analytics=tracker; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "tok"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.save_shop(context, b'{"name":"Mi tienda"}', "application/json")

        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=tok; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=rotated; Path=/; HttpOnly",
                "XSRF-TOKEN=csrf-rotated; Path=/",
            ),
        )

    def test_get_shop_propagates_not_found(self):
        _Handler.responses["GET /accounts/shop"] = (404, {"error": "sin_tienda"})

        result = self.client.get_shop(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.status_code, 404)
        self.assertEqual(result.body, {"error": "sin_tienda"})

    def test_get_shop_propagates_unauthorized(self):
        _Handler.responses["GET /accounts/shop"] = (401, {"error": "no_autenticado"})

        result = self.client.get_shop(AccountRequestContext())

        self.assertEqual(result.status_code, 401)
        self.assertEqual(result.body, {"error": "no_autenticado"})
        self.assertIsNone(_Handler.last_cookie)

    def test_save_shop_propagates_validation_rejection(self):
        _Handler.responses["PUT /accounts/shop"] = (422, {"error": "datos_invalidos"})

        result = self.client.save_shop(
            AccountRequestContext.from_session("tok"),
            b'{"name":""}',
            "application/json",
        )

        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.body, {"error": "datos_invalidos"})

    def test_shop_server_error_maps_to_unavailable(self):
        _Handler.responses["PUT /accounts/shop"] = (500, {"error": "down"})

        with self.assertRaises(AccountApiUnavailable):
            self.client.save_shop(
                AccountRequestContext.from_session("tok"),
                b"{}",
                "application/json",
            )

    def test_shop_connection_failure_maps_to_unavailable(self):
        self.server.shutdown()
        broken = AccountApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=0.5)

        with self.assertRaises(AccountApiUnavailable):
            broken.get_shop(AccountRequestContext.from_session("x"))

    def test_get_shop_specs_forwards_cookie_csrf_query_and_propagates_object(self):
        shop_specs = {
            "id": "spec-1",
            "shopId": "shop-1",
            "whatsappPhone": "+5215555555555",
            "contactEmail": "shop@example.com",
            "contactMethod": "whatsapp",
        }
        _Handler.responses["GET /accounts/shop-specs?filter=a%2Fb&page=1"] = (200, shop_specs)
        _Handler.set_cookie_headers = [
            "fes_session=rotated; Path=/; HttpOnly",
            "XSRF-TOKEN=csrf-rotated; Path=/",
            "analytics=tracker; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "abc"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.get_shop_specs(context, "filter=a%2Fb&page=1")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, shop_specs)
        self.assertEqual(_Handler.last_method, "GET")
        self.assertEqual(_Handler.last_path, "/accounts/shop-specs?filter=a%2Fb&page=1")
        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=abc; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=rotated; Path=/; HttpOnly",
                "XSRF-TOKEN=csrf-rotated; Path=/",
            ),
        )

    def test_get_shop_specs_without_query_uses_path_without_question_mark(self):
        _Handler.responses["GET /accounts/shop-specs"] = (200, {"id": "spec-1"})

        result = self.client.get_shop_specs(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.status_code, 200)
        self.assertEqual(_Handler.last_path, "/accounts/shop-specs")

    def test_get_shop_specs_propagates_not_found(self):
        _Handler.responses["GET /accounts/shop-specs"] = (404, {"error": "sin_specs"})

        result = self.client.get_shop_specs(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.status_code, 404)
        self.assertEqual(result.body, {"error": "sin_specs"})

    def test_save_shop_specs_forwards_body_content_type_query_and_propagates_object(self):
        body = (
            b'{"whatsappPhone":"+5215555555555",'
            b'"contactEmail":"shop@example.com","contactMethod":"whatsapp"}'
        )
        shop_specs = {
            "id": "spec-1",
            "shopId": "shop-1",
            "whatsappPhone": "+5215555555555",
            "contactEmail": "shop@example.com",
            "contactMethod": "whatsapp",
        }
        _Handler.responses["PUT /accounts/shop-specs?page=2"] = (200, shop_specs)
        _Handler.set_cookie_headers = [
            "fes_session=rotated; Path=/; HttpOnly",
            "XSRF-TOKEN=csrf-rotated; Path=/",
            "analytics=tracker; Path=/",
        ]
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "tok"),
                (CSRF_COOKIE_NAME, "csrf"),
            ),
            csrf_token="csrf",
        )

        result = self.client.save_shop_specs(
            context,
            body,
            "application/json; charset=utf-8",
            "page=2",
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, shop_specs)
        self.assertEqual(_Handler.last_method, "PUT")
        self.assertEqual(_Handler.last_path, "/accounts/shop-specs?page=2")
        self.assertEqual(_Handler.last_body, body)
        self.assertEqual(_Handler.last_content_type, "application/json; charset=utf-8")
        self.assertEqual(
            _Handler.last_cookie,
            f"{SESSION_COOKIE_NAME}=tok; {CSRF_COOKIE_NAME}=csrf",
        )
        self.assertEqual(_Handler.last_csrf_token, "csrf")
        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=rotated; Path=/; HttpOnly",
                "XSRF-TOKEN=csrf-rotated; Path=/",
            ),
        )

    def test_save_shop_specs_propagates_validation_rejection(self):
        error_body = {"error": "datos_invalidos", "message": "Teléfono inválido."}
        _Handler.responses["PUT /accounts/shop-specs"] = (422, error_body)

        result = self.client.save_shop_specs(
            AccountRequestContext.from_session("tok"),
            b'{"whatsappPhone":""}',
            "application/json",
        )

        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.body, error_body)
        self.assertEqual(_Handler.last_path, "/accounts/shop-specs")

    def test_shop_specs_server_error_maps_to_unavailable(self):
        _Handler.responses["GET /accounts/shop-specs"] = (503, {"error": "down"})

        with self.assertRaises(AccountApiUnavailable):
            self.client.get_shop_specs(AccountRequestContext.from_session("tok"))

    def test_shop_specs_connection_failure_maps_to_unavailable(self):
        self.server.shutdown()
        broken = AccountApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=0.5)

        with self.assertRaises(AccountApiUnavailable):
            broken.save_shop_specs(
                AccountRequestContext.from_session("tok"),
                b"{}",
                "application/json",
            )

    def test_identity_methods_post_body_and_content_type_to_matching_paths(self):
        cases = [
            ("register", "/accounts/register", 201),
            ("login", "/accounts/login", 200),
            ("verify_email", "/accounts/verify-email", 200),
            ("resend_verification", "/accounts/verify-email/resend", 200),
            ("request_password_reset", "/accounts/password/forgot", 200),
            ("reset_password", "/accounts/password/reset", 200),
        ]
        body = b'{"email":"a@b.c","password":"secret","return_to":"https://panel.example.com"}'
        content_type = "application/json; charset=utf-8"
        context = AccountRequestContext(
            cookies=(
                (SESSION_COOKIE_NAME, "session-token"),
                (CSRF_COOKIE_NAME, "csrf-token"),
            ),
            csrf_token="csrf-token",
        )
        request = AccountIdentityRequest(body, content_type, context)
        for method_name, path, status in cases:
            with self.subTest(method=method_name):
                response_body = {"flow": method_name}
                _Handler.responses[f"POST {path}"] = (status, response_body)

                result = getattr(self.client, method_name)(request)

                self.assertEqual(result.status_code, status)
                self.assertEqual(result.body, response_body)
                self.assertEqual(result.set_cookie_headers, ())
                self.assertEqual(_Handler.last_method, "POST")
                self.assertEqual(_Handler.last_path, path)
                self.assertEqual(_Handler.last_body, body)
                self.assertEqual(_Handler.last_content_type, content_type)
                self.assertEqual(
                    _Handler.last_cookie,
                    f"{SESSION_COOKIE_NAME}=session-token; {CSRF_COOKIE_NAME}=csrf-token",
                )
                self.assertEqual(_Handler.last_csrf_token, "csrf-token")

    def test_identity_propagates_validation_errors(self):
        _Handler.responses["POST /accounts/login"] = (
            401,
            {"error": "INVALID_CREDENTIALS"},
        )

        result = self.client.login(
            AccountIdentityRequest(
                b'{"email":"a@b.c"}',
                "application/json",
                AccountRequestContext(),
            )
        )

        self.assertEqual(result.status_code, 401)
        self.assertEqual(result.body, {"error": "INVALID_CREDENTIALS"})

    def test_identity_propagates_not_found_on_password_forgot(self):
        _Handler.responses["POST /accounts/password/forgot"] = (
            404,
            {"error": "EMAIL_NOT_FOUND"},
        )

        result = self.client.request_password_reset(
            AccountIdentityRequest(
                b'{"email":"a@b.c"}',
                "application/json",
                AccountRequestContext(),
            )
        )

        self.assertEqual(result.status_code, 404)
        self.assertEqual(result.body, {"error": "EMAIL_NOT_FOUND"})

    def test_identity_keeps_only_account_cookies_in_set_cookie_headers(self):
        _Handler.set_cookie_headers = [
            "fes_session=abc; Path=/; HttpOnly; Secure; SameSite=Lax",
            "XSRF-TOKEN=csrf; Path=/; Secure; SameSite=Lax",
            "analytics=tracker; Path=/",
        ]
        _Handler.responses["POST /accounts/login"] = (200, {"authenticated": True})

        result = self.client.login(
            AccountIdentityRequest(
                b'{"email":"a@b.c"}',
                "application/json",
                AccountRequestContext(),
            )
        )

        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=abc; Path=/; HttpOnly; Secure; SameSite=Lax",
                "XSRF-TOKEN=csrf; Path=/; Secure; SameSite=Lax",
            ),
        )

    def test_identity_server_error_maps_to_unavailable(self):
        _Handler.responses["POST /accounts/register"] = (503, {"error": "down"})

        with self.assertRaises(AccountApiUnavailable):
            self.client.register(
                AccountIdentityRequest(b"{}", "application/json", AccountRequestContext())
            )

    def test_identity_connection_failure_maps_to_unavailable(self):
        self.server.shutdown()
        broken = AccountApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=0.5)

        with self.assertRaises(AccountApiUnavailable):
            broken.verify_email(
                AccountIdentityRequest(b"{}", "application/json", AccountRequestContext())
            )

    def test_identity_uses_client_base_url_and_timeout(self):
        response = JsonHttpResponse(status_code=200, body={"ok": True})
        context = AccountRequestContext(
            cookies=((SESSION_COOKIE_NAME, "session-token"),),
            csrf_token="csrf-token",
        )
        with patch(
            "common.infrastructure.clients.account_api_client.request_json_response",
            return_value=response,
        ) as request_response:
            client = AccountApiClient("http://accounts.internal:8080/", timeout_seconds=1.75)

            result = client.register(
                AccountIdentityRequest(b'{"email":"a@b.c"}', "application/json", context)
            )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, {"ok": True})
        request_response.assert_called_once_with(
            "http://accounts.internal:8080",
            JsonRequest(
                "POST",
                "/accounts/register",
                1.75,
                headers={
                    "Cookie": f"{SESSION_COOKIE_NAME}=session-token",
                    CSRF_HEADER_NAME: "csrf-token",
                },
                body=b'{"email":"a@b.c"}',
                content_type="application/json",
            ),
        )
