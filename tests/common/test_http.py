import json
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

from common.http import (
    JsonHttpResponse,
    JsonRequest,
    RemoteServiceError,
    append_raw_query,
    is_timeout_error,
    request_json,
    request_json_response,
)


class _Handler(BaseHTTPRequestHandler):
    status = 200
    raw = b"{}"
    trace: str | None = None
    accept: str | None = None
    request_body: bytes | None = None
    request_content_type: str | None = None
    set_cookie_headers: list[str] = []

    def log_message(self, *args) -> None:
        return

    def do_GET(self) -> None:
        self._respond()

    def do_POST(self) -> None:
        self._respond()

    def do_PUT(self) -> None:
        self._respond()

    def _respond(self) -> None:
        _Handler.trace = self.headers.get("X-Trace")
        _Handler.accept = self.headers.get("Accept")
        _Handler.request_content_type = self.headers.get("Content-Type")
        length = int(self.headers.get("Content-Length") or 0)
        _Handler.request_body = self.rfile.read(length) if length else b""
        payload = _Handler.raw
        self.send_response(_Handler.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for cookie in _Handler.set_cookie_headers:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)


class RequestJsonTests(unittest.TestCase):
    def setUp(self):
        _Handler.status = 200
        _Handler.raw = b"{}"
        _Handler.trace = None
        _Handler.accept = None
        _Handler.request_body = None
        _Handler.request_content_type = None
        _Handler.set_cookie_headers = []
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_returns_json_object_and_sends_caller_headers(self):
        _Handler.raw = json.dumps({"ok": True}).encode("utf-8")
        call = JsonRequest("GET", "/catalog/products", 2, {"X-Trace": "1"})

        status_code, body = request_json(self.base_url, call)

        self.assertEqual(status_code, 200)
        self.assertEqual(body, {"ok": True})
        self.assertEqual(_Handler.trace, "1")
        self.assertEqual(_Handler.accept, "application/json")

    def test_returns_client_error_body(self):
        _Handler.status = 404
        _Handler.raw = json.dumps({"missing": True}).encode("utf-8")
        call = JsonRequest("GET", "/missing", 2)

        status_code, body = request_json(self.base_url, call)

        self.assertEqual(status_code, 404)
        self.assertEqual(body, {"missing": True})

    def test_response_captures_set_cookie_headers_on_success(self):
        _Handler.raw = json.dumps({"ok": True}).encode("utf-8")
        _Handler.set_cookie_headers = [
            "fes_session=abc; Path=/; HttpOnly",
            "other=xyz; Path=/",
        ]
        call = JsonRequest("POST", "/accounts/login", 2)

        result = request_json_response(self.base_url, call)

        self.assertIsInstance(result, JsonHttpResponse)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, {"ok": True})
        self.assertEqual(
            result.set_cookie_headers,
            ("fes_session=abc; Path=/; HttpOnly", "other=xyz; Path=/"),
        )

    def test_response_captures_set_cookie_headers_on_client_error(self):
        _Handler.status = 401
        _Handler.raw = json.dumps({"error": "EMAIL_NOT_VERIFIED"}).encode("utf-8")
        _Handler.set_cookie_headers = ["fes_session=abc; Path=/"]
        call = JsonRequest("POST", "/accounts/login", 2)

        result = request_json_response(self.base_url, call)

        self.assertEqual(result.status_code, 401)
        self.assertEqual(result.body, {"error": "EMAIL_NOT_VERIFIED"})
        self.assertEqual(result.set_cookie_headers, ("fes_session=abc; Path=/",))

    def test_response_without_cookies_has_empty_headers(self):
        call = JsonRequest("GET", "/accounts/session", 2)

        result = request_json_response(self.base_url, call)

        self.assertEqual(result.set_cookie_headers, ())

    def test_response_server_error_is_remote_failure(self):
        _Handler.status = 502
        _Handler.raw = json.dumps({"error": "down"}).encode("utf-8")
        call = JsonRequest("POST", "/accounts/login", 2)

        with self.assertRaises(RemoteServiceError):
            request_json_response(self.base_url, call)

    def test_response_invalid_json_is_remote_failure(self):
        _Handler.raw = b"not-json"
        call = JsonRequest("POST", "/accounts/login", 2)

        with self.assertRaises(RemoteServiceError):
            request_json_response(self.base_url, call)

    def test_response_connection_failure_is_remote_failure(self):
        self.server.shutdown()
        call = JsonRequest("POST", "/accounts/login", 0.5)

        with self.assertRaises(RemoteServiceError):
            request_json_response(self.base_url, call)

    def test_response_empty_body_is_empty_object(self):
        _Handler.status = 204
        _Handler.raw = b""
        call = JsonRequest("POST", "/accounts/verify-email", 2)

        result = request_json_response(self.base_url, call)

        self.assertEqual(result.status_code, 204)
        self.assertEqual(result.body, {})

    def test_server_error_is_remote_failure(self):
        _Handler.status = 503
        _Handler.raw = json.dumps({"error": "down"}).encode("utf-8")
        call = JsonRequest("GET", "/down", 2)

        with self.assertRaises(RemoteServiceError):
            request_json(self.base_url, call)

    def test_returns_json_array(self):
        _Handler.raw = b'[{"id":"product-1"}]'
        call = JsonRequest("GET", "/list", 2)

        status_code, body = request_json(self.base_url, call)

        self.assertEqual(status_code, 200)
        self.assertEqual(body, [{"id": "product-1"}])

    def test_invalid_json_is_remote_failure(self):
        _Handler.raw = b"not-json"
        call = JsonRequest("GET", "/bad", 2)

        with self.assertRaises(RemoteServiceError):
            request_json(self.base_url, call)

    def test_connection_failure_is_remote_failure(self):
        self.server.shutdown()
        call = JsonRequest("GET", "/gone", 0.5)

        with self.assertRaises(RemoteServiceError):
            request_json(self.base_url, call)

    def test_forwards_body_and_content_type(self):
        raw_body = b'{"name":"camisa"}'
        call = JsonRequest(
            "POST",
            "/catalog/products",
            2,
            body=raw_body,
            content_type="application/json",
        )

        status_code, body = request_json(self.base_url, call)

        self.assertEqual(status_code, 200)
        self.assertEqual(body, {})
        self.assertEqual(_Handler.request_body, raw_body)
        self.assertEqual(_Handler.request_content_type, "application/json")

    def test_forwards_multipart_body_and_content_type(self):
        raw_body = b'--boundary\r\nContent-Disposition: form-data; name="name"\r\n\r\ncamisa\r\n'
        content_type = "multipart/form-data; boundary=boundary"
        call = JsonRequest(
            "PUT", "/catalog/products/1", 2, body=raw_body, content_type=content_type
        )

        request_json(self.base_url, call)

        self.assertEqual(_Handler.request_body, raw_body)
        self.assertEqual(_Handler.request_content_type, content_type)


class AppendRawQueryTests(unittest.TestCase):
    def test_returns_path_when_query_is_empty(self):
        self.assertEqual(append_raw_query("/orders/sales", ""), "/orders/sales")
        self.assertEqual(append_raw_query("/orders/sales", None), "/orders/sales")

    def test_appends_pagination_query_verbatim(self):
        self.assertEqual(
            append_raw_query("/orders/sales", "page=1&size=20"),
            "/orders/sales?page=1&size=20",
        )

    def test_preserves_repeated_filters_and_encoding(self):
        query = "status=PLACED&status=SHIPPED&search=caf%C3%A9&name=mi+tienda"
        self.assertEqual(
            append_raw_query("/orders/sales", query),
            f"/orders/sales?{query}",
        )

    def test_does_not_reorder_or_decode_query(self):
        query = "size=20&page=1&filter=a%2Fb"
        self.assertEqual(
            append_raw_query("/accounts/shop-specs", query),
            f"/accounts/shop-specs?{query}",
        )


class IsTimeoutErrorTests(unittest.TestCase):
    def test_direct_timeout_error_is_timeout(self):
        self.assertTrue(is_timeout_error(TimeoutError()))

    def test_url_error_with_timeout_reason_is_timeout(self):
        self.assertTrue(is_timeout_error(urllib.error.URLError(TimeoutError())))

    def test_chained_timeout_is_timeout(self):
        try:
            try:
                raise TimeoutError
            except TimeoutError as cause:
                raise RemoteServiceError from cause
        except RemoteServiceError as exc:
            self.assertTrue(is_timeout_error(exc))

    def test_non_timeout_error_is_not_timeout(self):
        self.assertFalse(is_timeout_error(RemoteServiceError()))

    def test_plain_os_error_is_not_timeout(self):
        self.assertFalse(is_timeout_error(OSError("boom")))
