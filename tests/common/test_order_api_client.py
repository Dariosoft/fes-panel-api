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
from common.dtos import AccountRequestContext
from common.errors import OrderApiUnavailable
from common.http import JsonHttpResponse, JsonRequest
from common.infrastructure.clients import OrderApiClient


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
        status, body = _Handler.responses.get(key, (200, {}))
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for cookie in _Handler.set_cookie_headers:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)


class OrderApiClientTests(unittest.TestCase):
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
        self.client = OrderApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=2)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_list_sales_forwards_raw_query_cookies_and_propagates_page(self):
        page_body = {
            "items": [
                {
                    "id": "o1",
                    "status": "PLACED",
                    "totalsByCurrency": [{"currency": "USD", "total": 25.5}],
                }
            ],
            "page": 1,
            "size": 20,
            "total": 1,
        }
        path = "/orders/sales?page=1&size=20&status=PLACED&status=SHIPPED&name=caf%C3%A9"
        _Handler.responses[f"GET {path}"] = (200, page_body)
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

        result = self.client.list_sales(
            context,
            "page=1&size=20&status=PLACED&status=SHIPPED&name=caf%C3%A9",
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, page_body)
        self.assertEqual(_Handler.last_method, "GET")
        self.assertEqual(_Handler.last_path, path)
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

    def test_list_sales_without_query_uses_path_without_question_mark(self):
        _Handler.responses["GET /orders/sales"] = (200, {"items": []})

        result = self.client.list_sales(AccountRequestContext.from_session("abc"))

        self.assertEqual(result.status_code, 200)
        self.assertEqual(_Handler.last_path, "/orders/sales")

    def test_get_sale_forwards_query_and_propagates_detail_fields(self):
        detail = {
            "id": "o1",
            "status": "PREPARING",
            "permissions": ["accept", "ship"],
            "timeline": [
                {
                    "eventType": "PLACED",
                    "occurredAt": "2026-01-01T10:00:00Z",
                    "actorRole": "buyer",
                }
            ],
            "totalsByCurrency": [
                {"currency": "USD", "total": 10.0},
                {"currency": "MXN", "total": 200.0},
            ],
        }
        _Handler.responses["GET /orders/sales/o1?expand=items"] = (200, detail)

        result = self.client.get_sale(
            AccountRequestContext.from_session("abc"),
            "o1",
            "expand=items",
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, detail)
        self.assertEqual(_Handler.last_method, "GET")
        self.assertEqual(_Handler.last_path, "/orders/sales/o1?expand=items")

    def test_accept_sale_posts_to_accept_path_without_body(self):
        _Handler.responses["POST /orders/sales/o1/accept"] = (200, {"status": "PREPARING"})

        result = self.client.accept_sale(AccountRequestContext.from_session("abc"), "o1")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, {"status": "PREPARING"})
        self.assertEqual(_Handler.last_method, "POST")
        self.assertEqual(_Handler.last_path, "/orders/sales/o1/accept")
        self.assertEqual(_Handler.last_body, b"")
        self.assertIsNone(_Handler.last_content_type)

    def test_update_sale_items_forwards_body_content_type_and_query_verbatim(self):
        body = b'{"items":[{"productId":"p1","quantity":2}]}'
        updated = {
            "id": "o1",
            "status": "PREPARING",
            "permissions": ["ship"],
            "timeline": [
                {
                    "eventType": "ITEMS_UPDATED",
                    "occurredAt": "2026-01-01T11:00:00Z",
                    "actorRole": "seller",
                }
            ],
            "totalsByCurrency": [{"currency": "USD", "total": 20.0}],
        }
        _Handler.responses["PUT /orders/sales/o1/items?trace=1"] = (200, updated)
        context = AccountRequestContext(
            cookies=((SESSION_COOKIE_NAME, "tok"),),
            csrf_token="csrf",
        )

        result = self.client.update_sale_items(
            context,
            "o1",
            body,
            "application/json; charset=utf-8",
            "trace=1",
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, updated)
        self.assertEqual(_Handler.last_method, "PUT")
        self.assertEqual(_Handler.last_path, "/orders/sales/o1/items?trace=1")
        self.assertEqual(_Handler.last_body, body)
        self.assertEqual(_Handler.last_content_type, "application/json; charset=utf-8")
        self.assertEqual(_Handler.last_cookie, f"{SESSION_COOKIE_NAME}=tok")
        self.assertEqual(_Handler.last_csrf_token, "csrf")

    def test_ship_sale_posts_to_ship_path_and_propagates_states(self):
        for status_value in ("PLACED", "PREPARING", "SHIPPED", "RECEIVED"):
            with self.subTest(status=status_value):
                _Handler.responses["POST /orders/sales/o1/ship"] = (
                    200,
                    {"id": "o1", "status": status_value},
                )

                result = self.client.ship_sale(
                    AccountRequestContext.from_session("abc"),
                    "o1",
                )

                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.body["status"], status_value)
                self.assertEqual(_Handler.last_method, "POST")
                self.assertEqual(_Handler.last_path, "/orders/sales/o1/ship")
                self.assertIsNone(_Handler.last_content_type)

    def test_sale_client_error_is_propagated_verbatim(self):
        error_body = {
            "error": "estado_invalido",
            "message": "El pedido no puede enviarse en su estado actual.",
        }
        _Handler.responses["POST /orders/sales/o1/accept"] = (409, error_body)

        result = self.client.accept_sale(AccountRequestContext.from_session("abc"), "o1")

        self.assertEqual(result.status_code, 409)
        self.assertEqual(result.body, error_body)

    def test_sale_server_error_maps_to_unavailable(self):
        _Handler.responses["GET /orders/sales"] = (503, {"error": "down"})

        with self.assertRaises(OrderApiUnavailable):
            self.client.list_sales(AccountRequestContext.from_session("abc"))

    def test_sale_connection_failure_maps_to_unavailable(self):
        self.server.shutdown()
        broken = OrderApiClient(f"http://127.0.0.1:{self.port}", timeout_seconds=0.5)

        with self.assertRaises(OrderApiUnavailable):
            broken.ship_sale(AccountRequestContext.from_session("abc"), "o1")

    def test_sale_filters_only_account_cookies_in_set_cookie_headers(self):
        _Handler.responses["GET /orders/sales/o1"] = (200, {"id": "o1"})
        _Handler.set_cookie_headers = [
            "fes_session=abc; Path=/; HttpOnly; Secure; SameSite=Lax",
            "XSRF-TOKEN=csrf; Path=/; Secure; SameSite=Lax",
            "analytics=tracker; Path=/",
        ]

        result = self.client.get_sale(AccountRequestContext.from_session("abc"), "o1")

        self.assertEqual(
            result.set_cookie_headers,
            (
                "fes_session=abc; Path=/; HttpOnly; Secure; SameSite=Lax",
                "XSRF-TOKEN=csrf; Path=/; Secure; SameSite=Lax",
            ),
        )

    def test_uses_client_base_url_timeout_query_and_body(self):
        response = JsonHttpResponse(status_code=200, body={"ok": True})
        context = AccountRequestContext(
            cookies=((SESSION_COOKIE_NAME, "session-token"),),
            csrf_token="csrf-token",
        )
        with patch(
            "common.infrastructure.clients.order_api_client.request_json_response",
            return_value=response,
        ) as request_response:
            client = OrderApiClient("http://orders.internal:8080/", timeout_seconds=1.75)

            result = client.update_sale_items(
                context,
                "o1",
                b'{"items":[]}',
                "application/json",
                "page=1&size=20",
            )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, {"ok": True})
        request_response.assert_called_once_with(
            "http://orders.internal:8080",
            JsonRequest(
                "PUT",
                "/orders/sales/o1/items?page=1&size=20",
                1.75,
                headers={
                    "Cookie": f"{SESSION_COOKIE_NAME}=session-token",
                    CSRF_HEADER_NAME: "csrf-token",
                },
                body=b'{"items":[]}',
                content_type="application/json",
            ),
        )
