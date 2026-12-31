import unittest

from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway
from tests.sales.fakes import FakeOrderGateway


class SalesPortsTests(unittest.TestCase):
    def test_fake_gateway_satisfies_order_api_gateway(self):
        gateway: OrderApiGateway = FakeOrderGateway(
            response=ServiceResponse(status_code=200, body={"items": []})
        )
        context = AccountRequestContext.from_session("cookie")

        self.assertIsInstance(gateway.list_sales(context), ServiceResponse)
        self.assertIsInstance(gateway.get_sale(context, "o1"), ServiceResponse)
        self.assertIsInstance(gateway.accept_sale(context, "o1"), ServiceResponse)
        self.assertIsInstance(
            gateway.update_sale_items(context, "o1", b"{}", "application/json"),
            ServiceResponse,
        )
        self.assertIsInstance(gateway.ship_sale(context, "o1"), ServiceResponse)
        self.assertEqual(
            gateway.calls,
            [
                ("list_sales", context, ""),
                ("get_sale", context, "o1", ""),
                ("accept_sale", context, "o1", ""),
                (
                    "update_sale_items",
                    context,
                    "o1",
                    b"{}",
                    "application/json",
                    "",
                ),
                ("ship_sale", context, "o1", ""),
            ],
        )
