import unittest

from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import AccountApiGateway
from tests.shops.fakes import FakeShopGateway


class ShopPortsTests(unittest.TestCase):
    def test_fake_gateway_satisfies_account_api_gateway(self):
        gateway: AccountApiGateway = FakeShopGateway(
            response=ServiceResponse(status_code=200, body={"name": "Mi tienda"})
        )

        context = AccountRequestContext.from_session("cookie")
        shop = gateway.get_shop(context)
        saved = gateway.save_shop(context, b'{"name":"Mi tienda"}', "application/json")
        specs = gateway.get_shop_specs(context, "page=1&size=20")
        saved_specs = gateway.save_shop_specs(
            context,
            b'{"whatsappPhone":"+5215555555555"}',
            "application/json",
            "filter=a%2Fb",
        )

        self.assertIsInstance(shop, ServiceResponse)
        self.assertEqual(shop.status_code, 200)
        self.assertIsInstance(saved, ServiceResponse)
        self.assertEqual(saved.status_code, 200)
        self.assertIsInstance(specs, ServiceResponse)
        self.assertEqual(specs.status_code, 200)
        self.assertIsInstance(saved_specs, ServiceResponse)
        self.assertEqual(saved_specs.status_code, 200)
        self.assertEqual(
            gateway.calls,
            [
                ("get_shop", context),
                ("save_shop", context, b'{"name":"Mi tienda"}', "application/json"),
                ("get_shop_specs", context, "page=1&size=20"),
                (
                    "save_shop_specs",
                    context,
                    b'{"whatsappPhone":"+5215555555555"}',
                    "application/json",
                    "filter=a%2Fb",
                ),
            ],
        )
