from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from common.contracts.account_api import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from common.dtos import AccountRequestContext, AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable, OrderApiUnavailable

_ORDERS_UNAVAILABLE_BODY = {
    "error": "servicio_no_disponible",
    "message": "El servicio de pedidos no está disponible. Inténtalo de nuevo más tarde.",
}


class _SessionGateway:
    def __init__(
        self,
        session: AccountSession | None = None,
        error: Exception | None = None,
    ) -> None:
        self._session = session or AccountSession(
            status_code=200,
            body={"authenticated": True, "id": "acc-1"},
            authenticated=True,
            account_id="acc-1",
        )
        self._error = error
        self.calls: list[tuple] = []

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        self.calls.append(("get_session", context))
        if self._error:
            raise self._error
        return self._session


class _OrderGateway:
    def __init__(
        self,
        response: ServiceResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self._response = response or ServiceResponse(status_code=200, body={"ok": True})
        self._error = error
        self.calls: list[tuple] = []

    def _respond(self, call: tuple) -> ServiceResponse:
        self.calls.append(call)
        if self._error:
            raise self._error
        return self._response

    def list_sales(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        return self._respond(("list_sales", context, query_string))

    def get_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        return self._respond(("get_sale", context, order_id, query_string))

    def accept_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        return self._respond(("accept_sale", context, order_id, query_string))

    def update_sale_items(
        self,
        context: AccountRequestContext,
        order_id: str,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        return self._respond(
            ("update_sale_items", context, order_id, body, content_type, query_string)
        )

    def ship_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        return self._respond(("ship_sale", context, order_id, query_string))


class PanelSalesOperationTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.cookies[SESSION_COOKIE_NAME] = "tok"
        self.client.cookies[CSRF_COOKIE_NAME] = "csrf"

    def _run(
        self,
        method: str,
        path: str,
        session_gateway: _SessionGateway,
        order_gateway: _OrderGateway,
        **kwargs,
    ):
        with patch.multiple(
            "sales.api.panel_session",
            build_account_api_gateway=lambda: session_gateway,
            build_order_api_gateway=lambda: order_gateway,
        ):
            return getattr(self.client, method)(path, **kwargs)

    def test_list_without_session_returns_401_without_calling_order_api(self):
        session_gateway = _SessionGateway(
            session=AccountSession(
                status_code=200,
                body={"authenticated": False},
                authenticated=False,
                account_id=None,
            )
        )
        order_gateway = _OrderGateway()

        response = self._run(
            "get",
            "/panel/sales",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "no_autenticado")
        self.assertIn("message", response.json())
        self.assertEqual(
            [call[0] for call in session_gateway.calls],
            ["get_session"],
        )
        self.assertEqual(order_gateway.calls, [])
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_sales_when_accounts_down_returns_503_without_calling_order_api(self):
        session_gateway = _SessionGateway(error=AccountApiUnavailable())
        order_gateway = _OrderGateway()

        response = self._run(
            "get",
            "/panel/sales",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "error": "servicio_no_disponible",
                "message": "El servicio de cuentas no está disponible. "
                "Inténtalo de nuevo más tarde.",
            },
        )
        self.assertEqual(order_gateway.calls, [])
        self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
        self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_list_forwards_raw_query_filters_and_propagates_totals_by_currency(self):
        page_body = {
            "items": [
                {
                    "id": "o1",
                    "status": "PLACED",
                    "totalsByCurrency": [
                        {"currency": "USD", "total": 25.5},
                        {"currency": "MXN", "total": 500.0},
                    ],
                }
            ],
            "page": 1,
            "size": 20,
            "total": 1,
        }
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(response=ServiceResponse(status_code=200, body=page_body))

        response = self._run(
            "get",
            "/panel/sales?page=1&size=20&status=PLACED&status=SHIPPED&name=caf%C3%A9",
            session_gateway,
            order_gateway,
            HTTP_X_XSRF_TOKEN="csrf",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), page_body)
        self.assertEqual(
            order_gateway.calls[0],
            (
                "list_sales",
                order_gateway.calls[0][1],
                "page=1&size=20&status=PLACED&status=SHIPPED&name=caf%C3%A9",
            ),
        )
        context = order_gateway.calls[0][1]
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(context.cookie_value(CSRF_COOKIE_NAME), "csrf")
        self.assertEqual(context.csrf_token, "csrf")

    def test_list_without_query_forwards_empty_query(self):
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway()

        self._run("get", "/panel/sales", session_gateway, order_gateway)

        self.assertEqual(order_gateway.calls[0][0], "list_sales")
        self.assertEqual(order_gateway.calls[0][2], "")

    def test_detail_propagates_permissions_timeline_and_totals_by_currency(self):
        detail = {
            "id": "o1",
            "status": "PREPARING",
            "permissions": ["accept", "update_items", "ship"],
            "timeline": [
                {
                    "eventType": "PLACED",
                    "occurredAt": "2026-01-01T10:00:00Z",
                    "actorRole": "buyer",
                },
                {
                    "eventType": "ACCEPTED",
                    "occurredAt": "2026-01-01T10:05:00Z",
                    "actorRole": "seller",
                },
            ],
            "totalsByCurrency": [{"currency": "USD", "total": 25.5}],
        }
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(response=ServiceResponse(status_code=200, body=detail))

        response = self._run(
            "get",
            "/panel/sales/o1?expand=items&trace=a%2Fb",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), detail)
        name, _context, order_id, query_string = order_gateway.calls[0]
        self.assertEqual(name, "get_sale")
        self.assertEqual(order_id, "o1")
        self.assertEqual(query_string, "expand=items&trace=a%2Fb")

    def test_states_are_propagated_without_translation(self):
        session_gateway = _SessionGateway()
        for status_value in ("PLACED", "PREPARING", "SHIPPED", "RECEIVED"):
            with self.subTest(status=status_value):
                order_gateway = _OrderGateway(
                    response=ServiceResponse(
                        status_code=200,
                        body={"id": "o1", "status": status_value},
                    )
                )

                response = self._run(
                    "get",
                    "/panel/sales/o1",
                    session_gateway,
                    order_gateway,
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["status"], status_value)

    def test_accept_forwards_order_id_query_and_propagates_response(self):
        body = {"id": "o1", "status": "PREPARING"}
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(response=ServiceResponse(status_code=200, body=body))

        response = self._run(
            "post",
            "/panel/sales/o1/accept?trace=1",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), body)
        name, _context, order_id, query_string = order_gateway.calls[0]
        self.assertEqual(name, "accept_sale")
        self.assertEqual(order_id, "o1")
        self.assertEqual(query_string, "trace=1")

    def test_update_items_forwards_order_id_body_content_type_and_query(self):
        raw_body = b'{"items":[{"productId":"p1","quantity":2}]}'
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
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(response=ServiceResponse(status_code=200, body=updated))

        response = self._run(
            "put",
            "/panel/sales/o1/items?trace=a%2Fb",
            session_gateway,
            order_gateway,
            data=raw_body,
            content_type="application/json; charset=utf-8",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), updated)
        name, context, order_id, body, content_type, query_string = order_gateway.calls[0]
        self.assertEqual(name, "update_sale_items")
        self.assertEqual(order_id, "o1")
        self.assertEqual(context.cookie_value(SESSION_COOKIE_NAME), "tok")
        self.assertEqual(body, raw_body)
        self.assertEqual(content_type, "application/json; charset=utf-8")
        self.assertEqual(query_string, "trace=a%2Fb")

    def test_ship_forwards_order_id_query_and_propagates_response(self):
        body = {"id": "o1", "status": "SHIPPED"}
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(response=ServiceResponse(status_code=200, body=body))

        response = self._run(
            "post",
            "/panel/sales/o1/ship?trace=1",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), body)
        self.assertEqual(
            order_gateway.calls[0],
            ("ship_sale", order_gateway.calls[0][1], "o1", "trace=1"),
        )

    def test_order_client_error_is_propagated_verbatim(self):
        error_body = {"error": "estado_invalido", "message": "El pedido ya fue enviado."}
        session_gateway = _SessionGateway()
        for method, path in (
            ("get", "/panel/sales/missing"),
            ("post", "/panel/sales/o1/accept"),
            ("put", "/panel/sales/o1/items"),
            ("post", "/panel/sales/o1/ship"),
        ):
            with self.subTest(path=path):
                order_gateway = _OrderGateway(
                    response=ServiceResponse(status_code=409, body=error_body)
                )

                request_kwargs = (
                    {} if method == "get" else {"data": b"{}", "content_type": "application/json"}
                )
                response = self._run(
                    method,
                    path,
                    session_gateway,
                    order_gateway,
                    **request_kwargs,
                )

                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json(), error_body)

    def test_order_unavailable_returns_503_and_keeps_session(self):
        session_gateway = _SessionGateway()
        for method, path in (
            ("get", "/panel/sales"),
            ("get", "/panel/sales/o1"),
            ("post", "/panel/sales/o1/accept"),
            ("put", "/panel/sales/o1/items"),
            ("post", "/panel/sales/o1/ship"),
        ):
            with self.subTest(path=path):
                order_gateway = _OrderGateway(error=OrderApiUnavailable())

                request_kwargs = (
                    {} if method == "get" else {"data": b"{}", "content_type": "application/json"}
                )
                response = self._run(
                    method,
                    path,
                    session_gateway,
                    order_gateway,
                    **request_kwargs,
                )

                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), _ORDERS_UNAVAILABLE_BODY)
                self.assertNotIn(SESSION_COOKIE_NAME, response.cookies)
                self.assertEqual(self.client.cookies[SESSION_COOKIE_NAME].value, "tok")

    def test_order_set_cookie_headers_are_filtered_and_propagated(self):
        session_gateway = _SessionGateway()
        order_gateway = _OrderGateway(
            response=ServiceResponse(
                status_code=200,
                body={"id": "o1"},
                set_cookie_headers=(
                    "fes_session=rotated; Path=/; HttpOnly",
                    "XSRF-TOKEN=csrf-rotated; Path=/",
                    "analytics=tracker; Path=/",
                ),
            )
        )

        response = self._run(
            "get",
            "/panel/sales/o1",
            session_gateway,
            order_gateway,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.cookies[SESSION_COOKIE_NAME].value, "rotated")
        self.assertEqual(response.cookies[CSRF_COOKIE_NAME].value, "csrf-rotated")
        self.assertNotIn("analytics", response.cookies)
