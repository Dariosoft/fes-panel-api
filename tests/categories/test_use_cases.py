import unittest

from categories.use_cases import (
    create_category,
    delete_category,
    list_categories,
    resolve_panel_owner,
    save_category_order,
    update_category,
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
    def test_authenticated_session_returns_session_with_account_id(self):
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

    def save_category_order(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        self.calls.append(("save_category_order", owner_account_id, body, content_type))
        return self._response

    def delete_category(self, owner_account_id: str, category_id: str) -> ServiceResponse:
        self.calls.append(("delete_category", owner_account_id, category_id))
        return self._response


class CategoryUseCasesTests(unittest.TestCase):
    def test_list_categories_forwards_owner(self):
        gateway = _CatalogGateway()

        result = list_categories(gateway, "acc-1")

        self.assertEqual(gateway.calls, [("list_categories", "acc-1")])
        self.assertEqual(result.status_code, 200)

    def test_create_category_forwards_owner_and_body_verbatim(self):
        gateway = _CatalogGateway()
        body = b'{"ownerAccountId":"intruso","name":"ropa"}'

        create_category(gateway, "acc-session", body, "application/json")

        self.assertEqual(
            gateway.calls,
            [("create_category", "acc-session", body, "application/json")],
        )

    def test_update_category_forwards_owner_id_and_body_verbatim(self):
        gateway = _CatalogGateway()
        body = b'{"name":"nueva"}'

        update_category(gateway, "acc-1", "c9", body, "multipart/form-data; boundary=x")

        self.assertEqual(
            gateway.calls,
            [("update_category", "acc-1", "c9", body, "multipart/form-data; boundary=x")],
        )

    def test_save_category_order_forwards_owner_and_body_verbatim(self):
        gateway = _CatalogGateway()
        body = b'[{"id":"c1","name":"Ropa","order":1}]'

        save_category_order(gateway, "acc-1", body, "application/json")

        self.assertEqual(
            gateway.calls,
            [("save_category_order", "acc-1", body, "application/json")],
        )

    def test_delete_category_forwards_owner_and_id(self):
        gateway = _CatalogGateway()

        delete_category(gateway, "acc-1", "c9")

        self.assertEqual(gateway.calls, [("delete_category", "acc-1", "c9")])

    def test_response_status_and_body_are_propagated(self):
        gateway = _CatalogGateway(
            response=ServiceResponse(status_code=422, body={"error": "datos_invalidos"})
        )

        result = create_category(gateway, "acc-1", b"{}", "application/json")

        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.body, {"error": "datos_invalidos"})
