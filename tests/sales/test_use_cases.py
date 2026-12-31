import unittest

from common.dtos import AccountRequestContext, ServiceResponse
from common.errors import OrderApiUnavailable
from sales.use_cases import (
    accept_sale,
    get_sale,
    list_sales,
    ship_sale,
    update_sale_items,
)
from tests.sales.fakes import FakeOrderGateway


class SalesUseCaseTests(unittest.TestCase):
    def setUp(self):
        self.context = AccountRequestContext(
            cookies=(("fes_session", "cookie"), ("XSRF-TOKEN", "csrf")),
            csrf_token="csrf",
        )

    def test_list_sales_delegates_context_and_raw_query(self):
        response = ServiceResponse(
            status_code=200,
            body={
                "items": [
                    {
                        "id": "o1",
                        "status": "PLACED",
                        "totalsByCurrency": [{"currency": "USD", "total": 10.5}],
                    }
                ],
                "page": 1,
                "size": 20,
            },
        )
        gateway = FakeOrderGateway(response=response)

        result = list_sales(gateway, self.context, "page=1&size=20&status=PLACED")

        self.assertIs(result, response)
        self.assertEqual(
            gateway.calls,
            [("list_sales", self.context, "page=1&size=20&status=PLACED")],
        )

    def test_get_sale_delegates_order_id_and_raw_query(self):
        response = ServiceResponse(
            status_code=200,
            body={
                "id": "o1",
                "status": "PREPARING",
                "permissions": ["ship"],
                "timeline": [
                    {
                        "eventType": "PLACED",
                        "occurredAt": "2026-01-01T10:00:00Z",
                        "actorRole": "buyer",
                    }
                ],
                "totalsByCurrency": [{"currency": "USD", "total": 10.5}],
            },
        )
        gateway = FakeOrderGateway(response=response)

        result = get_sale(gateway, self.context, "o1", "expand=items&trace=a%2Fb")

        self.assertIs(result, response)
        self.assertEqual(
            gateway.calls,
            [("get_sale", self.context, "o1", "expand=items&trace=a%2Fb")],
        )

    def test_accept_sale_delegates_without_validation(self):
        response = ServiceResponse(status_code=200, body={"status": "PREPARING"})
        gateway = FakeOrderGateway(response=response)

        result = accept_sale(gateway, self.context, "any-order", "page=2")

        self.assertIs(result, response)
        self.assertEqual(
            gateway.calls,
            [("accept_sale", self.context, "any-order", "page=2")],
        )

    def test_update_sale_items_delegates_body_and_content_type_verbatim(self):
        body = b'{"items":[{"productId":"p1","quantity":2}],"note":"caf\xc3\xa9"}'
        response = ServiceResponse(
            status_code=200,
            body={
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
                "totalsByCurrency": [{"currency": "MXN", "total": 200.0}],
            },
        )
        gateway = FakeOrderGateway(response=response)

        result = update_sale_items(
            gateway,
            self.context,
            "o1",
            body,
            "application/json; charset=utf-8",
            "page=1",
        )

        self.assertIs(result, response)
        self.assertEqual(
            gateway.calls,
            [
                (
                    "update_sale_items",
                    self.context,
                    "o1",
                    body,
                    "application/json; charset=utf-8",
                    "page=1",
                )
            ],
        )
        self.assertIs(gateway.calls[0][3], body)

    def test_ship_sale_delegates_and_preserves_states(self):
        for status_value in ("PLACED", "PREPARING", "SHIPPED", "RECEIVED"):
            with self.subTest(status=status_value):
                response = ServiceResponse(
                    status_code=200,
                    body={"id": "o1", "status": status_value},
                )
                gateway = FakeOrderGateway(response=response)

                result = ship_sale(gateway, self.context, "o1", "trace=1")

                self.assertIs(result, response)
                self.assertEqual(
                    gateway.calls,
                    [("ship_sale", self.context, "o1", "trace=1")],
                )
                self.assertEqual(result.body["status"], status_value)

    def test_unavailable_error_is_propagated(self):
        gateway = FakeOrderGateway(error=OrderApiUnavailable())

        with self.assertRaises(OrderApiUnavailable):
            list_sales(gateway, self.context, "")
        with self.assertRaises(OrderApiUnavailable):
            get_sale(gateway, self.context, "o1", "")
        with self.assertRaises(OrderApiUnavailable):
            accept_sale(gateway, self.context, "o1", "")
        with self.assertRaises(OrderApiUnavailable):
            update_sale_items(gateway, self.context, "o1", b"{}", "application/json", "")
        with self.assertRaises(OrderApiUnavailable):
            ship_sale(gateway, self.context, "o1", "")
