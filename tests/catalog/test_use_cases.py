import unittest

from catalog.use_cases import (
    create_product,
    delete_product,
    list_products,
    publish,
    publish_catalog,
    resolve_panel_owner,
    unpublish,
    update_product,
)
from common.dtos import AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable


class _SessionGateway:
    def __init__(self, session: AccountSession | None = None, error: Exception | None = None):
        self._session = session
        self._error = error
        self.last_cookie = None

    def get_session(self, fes_session: str | None) -> AccountSession:
        self.last_cookie = fes_session
        if self._error:
            raise self._error
        return self._session


class ResolvePanelOwnerTests(unittest.TestCase):
    def test_authenticated_session_returns_account_id(self):
        gateway = _SessionGateway(AccountSession(200, {}, True, "acc-1"))

        session = resolve_panel_owner(gateway, "cookie-value")

        self.assertTrue(session.authenticated)
        self.assertEqual(session.account_id, "acc-1")
        self.assertEqual(gateway.last_cookie, "cookie-value")

    def test_anonymous_session_is_not_reinterpreted(self):
        gateway = _SessionGateway(AccountSession(200, {}, False, None))

        session = resolve_panel_owner(gateway, None)

        self.assertFalse(session.authenticated)
        self.assertIsNone(session.account_id)

    def test_infrastructure_failure_becomes_unavailable(self):
        gateway = _SessionGateway(error=TimeoutError("boom"))

        with self.assertRaises(AccountApiUnavailable):
            resolve_panel_owner(gateway, "x")

    def test_existing_unavailable_error_is_propagated(self):
        gateway = _SessionGateway(error=AccountApiUnavailable())

        with self.assertRaises(AccountApiUnavailable):
            resolve_panel_owner(gateway, "x")


class _CatalogGateway:
    def __init__(self, response: ServiceResponse | None = None):
        self._response = response or ServiceResponse(status_code=200, body={})
        self.calls: list[tuple] = []

    def list_products(self, owner_account_id: str, name: str | None = None) -> ServiceResponse:
        self.calls.append(("list_products", owner_account_id, name))
        return self._response

    def create_product(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        self.calls.append(("create_product", owner_account_id, body, content_type))
        return self._response

    def update_product(
        self,
        owner_account_id: str,
        product_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        self.calls.append(("update_product", owner_account_id, product_id, body, content_type))
        return self._response

    def delete_product(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        self.calls.append(("delete_product", owner_account_id, product_id))
        return self._response

    def publish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        self.calls.append(("publish", owner_account_id, product_id))
        return self._response

    def unpublish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        self.calls.append(("unpublish", owner_account_id, product_id))
        return self._response

    def publish_catalog(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        self.calls.append(("publish_catalog", owner_account_id, body, content_type))
        return self._response

    def list_categories(self, owner_account_id: str) -> ServiceResponse:
        self.calls.append(("list_categories", owner_account_id))
        return self._response

    def create_category(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        self.calls.append(("create_category", owner_account_id, body, content_type))
        return self._response

    def update_category(
        self,
        owner_account_id: str,
        category_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        self.calls.append(("update_category", owner_account_id, category_id, body, content_type))
        return self._response

    def delete_category(self, owner_account_id: str, category_id: str) -> ServiceResponse:
        self.calls.append(("delete_category", owner_account_id, category_id))
        return self._response


class ProductUseCasesTests(unittest.TestCase):
    def test_list_products_forwards_owner(self):
        gateway = _CatalogGateway()
        result = list_products(gateway, "acc-1")
        self.assertEqual(gateway.calls, [("list_products", "acc-1", None)])
        self.assertEqual(result.status_code, 200)

    def test_create_product_forwards_owner_and_body(self):
        gateway = _CatalogGateway()
        create_product(gateway, "acc-1", b'{"name":"camisa"}', "application/json")
        self.assertEqual(
            gateway.calls,
            [("create_product", "acc-1", b'{"name":"camisa"}', "application/json")],
        )

    def test_create_product_forwards_body_verbatim_and_session_owner(self):
        gateway = _CatalogGateway()
        body = b'{"ownerAccountId":"intruso","name":"camisa"}'

        create_product(gateway, "acc-session", body, "application/json")

        self.assertEqual(
            gateway.calls,
            [("create_product", "acc-session", body, "application/json")],
        )

    def test_update_product_forwards_owner_id_and_body(self):
        gateway = _CatalogGateway()
        update_product(gateway, "acc-1", "p9", b'{"name":"x"}', "multipart/form-data")
        self.assertEqual(
            gateway.calls,
            [("update_product", "acc-1", "p9", b'{"name":"x"}', "multipart/form-data")],
        )

    def test_delete_product_forwards_owner_and_id(self):
        gateway = _CatalogGateway()
        delete_product(gateway, "acc-1", "p9")
        self.assertEqual(gateway.calls, [("delete_product", "acc-1", "p9")])

    def test_publish_forwards_owner_and_id(self):
        gateway = _CatalogGateway()
        publish(gateway, "acc-1", "p9")
        self.assertEqual(gateway.calls, [("publish", "acc-1", "p9")])

    def test_unpublish_forwards_owner_and_id(self):
        gateway = _CatalogGateway()
        unpublish(gateway, "acc-1", "p9")
        self.assertEqual(gateway.calls, [("unpublish", "acc-1", "p9")])

    def test_publish_catalog_forwards_owner_and_body(self):
        gateway = _CatalogGateway()
        publish_catalog(gateway, "acc-1", b'{"products":[]}', "application/json")
        self.assertEqual(
            gateway.calls,
            [("publish_catalog", "acc-1", b'{"products":[]}', "application/json")],
        )

    def test_publish_catalog_zero_published_is_propagated(self):
        gateway = _CatalogGateway(response=ServiceResponse(status_code=200, body={"published": 0}))

        result = publish_catalog(gateway, "acc-1", b"{}", "application/json")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.body, {"published": 0})
