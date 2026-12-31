import unittest

from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
    AccountSession,
    ServiceResponse,
)
from common.ports import AccountApiGateway, CatalogApiGateway


class FakeAccountApiGateway:
    def get_session(self, context: AccountRequestContext) -> AccountSession:
        if context.cookie_value("fes_session"):
            return AccountSession(200, {"authenticated": True}, True, "acc-1")
        return AccountSession(200, {"authenticated": False}, False, None)

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        raise AssertionError("logout should not be called")

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        raise AssertionError("get_shop should not be called")

    def save_shop(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        raise AssertionError("save_shop should not be called")

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        raise AssertionError("get_shop_specs should not be called")

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        raise AssertionError("save_shop_specs should not be called")

    def register(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        raise AssertionError("register should not be called")

    def login(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        raise AssertionError("login should not be called")

    def verify_email(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        raise AssertionError("verify_email should not be called")

    def resend_verification(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        raise AssertionError("resend_verification should not be called")

    def request_password_reset(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        raise AssertionError("request_password_reset should not be called")

    def reset_password(
        self,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        raise AssertionError("reset_password should not be called")


class FakeCatalogGateway:
    def _response(self) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={})

    def list_products(
        self,
        owner_account_id: str,
        name: str | None = None,
        page: str | None = None,
        size: str | None = None,
    ) -> ServiceResponse:
        return self._response()

    def create_product(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        return self._response()

    def update_product(
        self,
        owner_account_id: str,
        product_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return self._response()

    def delete_product(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        return self._response()

    def publish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        return self._response()

    def unpublish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        return self._response()

    def publish_catalog(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        return self._response()

    def list_categories(self, owner_account_id: str) -> ServiceResponse:
        return self._response()

    def persist_categories(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        return self._response()


class CategoryPortsTests(unittest.TestCase):
    def test_fakes_implement_ports(self):
        session_gateway: AccountApiGateway = FakeAccountApiGateway()
        catalog_gateway: CatalogApiGateway = FakeCatalogGateway()

        session = session_gateway.get_session(AccountRequestContext.from_session("cookie"))
        self.assertTrue(session.authenticated)
        self.assertEqual(session.account_id, "acc-1")

        self.assertIsInstance(catalog_gateway.list_products("acc-1"), ServiceResponse)
        self.assertIsInstance(catalog_gateway.list_categories("acc-1"), ServiceResponse)
        self.assertIsInstance(
            catalog_gateway.persist_categories("acc-1", b"[]", "application/json"),
            ServiceResponse,
        )
