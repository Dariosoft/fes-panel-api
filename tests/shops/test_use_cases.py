import unittest

from common.dtos import AccountRequestContext, ServiceResponse
from common.errors import AccountApiUnavailable
from shops.use_cases import get_shop, save_shop
from tests.shops.fakes import FakeShopGateway


class ShopUseCaseTests(unittest.TestCase):
    def test_get_shop_delegates_and_returns_response(self):
        response = ServiceResponse(
            status_code=200,
            body={"name": "Mi tienda", "description": None},
        )
        gateway = FakeShopGateway(response=response)
        context = AccountRequestContext.from_session("cookie")

        result = get_shop(gateway, context)

        self.assertIs(result, response)
        self.assertEqual(gateway.calls, [("get_shop", context)])

    def test_get_shop_forwards_missing_session(self):
        gateway = FakeShopGateway()
        context = AccountRequestContext()

        get_shop(gateway, context)

        self.assertEqual(gateway.calls, [("get_shop", context)])

    def test_get_shop_forwards_account_cookies_and_csrf_token(self):
        gateway = FakeShopGateway()
        context = AccountRequestContext(
            cookies=(("fes_session", "cookie"), ("XSRF-TOKEN", "csrf")),
            csrf_token="csrf",
        )

        get_shop(gateway, context)

        forwarded = gateway.calls[0][1]
        self.assertEqual(forwarded, context)
        self.assertEqual(forwarded.cookie_value("fes_session"), "cookie")
        self.assertEqual(forwarded.cookie_value("XSRF-TOKEN"), "csrf")
        self.assertEqual(forwarded.csrf_token, "csrf")

    def test_save_shop_forwards_arguments_verbatim(self):
        body = b'{"name":"Mi tienda","description":"Hola"}'
        gateway = FakeShopGateway()
        context = AccountRequestContext.from_session("cookie")

        save_shop(gateway, context, body, "application/json")

        self.assertEqual(
            gateway.calls,
            [("save_shop", context, body, "application/json")],
        )
        self.assertIs(gateway.calls[0][2], body)

    def test_save_shop_preserves_body_bytes(self):
        body = b'{"name":"caf\xc3\xa9","description":null}'
        gateway = FakeShopGateway()
        context = AccountRequestContext()

        save_shop(gateway, context, body, "application/json")

        forwarded = gateway.calls[0][2]
        self.assertEqual(forwarded, body)
        self.assertEqual(gateway.calls[0][1], context)

    def test_unavailable_error_is_propagated(self):
        gateway = FakeShopGateway(error=AccountApiUnavailable())

        with self.assertRaises(AccountApiUnavailable):
            get_shop(gateway, AccountRequestContext.from_session("cookie"))

    def test_save_returns_gateway_response(self):
        response = ServiceResponse(status_code=200, body={"name": "Nueva"})
        gateway = FakeShopGateway(response=response)

        result = save_shop(
            gateway,
            AccountRequestContext.from_session("cookie"),
            b"{}",
            "application/json",
        )

        self.assertIs(result, response)
