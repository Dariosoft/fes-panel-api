import unittest

from categories.use_cases import list_categories, persist_categories, resolve_panel_owner
from common.contracts.account_api import SESSION_COOKIE_NAME
from common.dtos import AccountRequestContext, AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable


class _SessionGateway:
    def __init__(self, session: AccountSession | None = None, error: Exception | None = None):
        self._session = session
        self._error = error
        self.last_cookie = None

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        self.last_cookie = context.cookie_value(SESSION_COOKIE_NAME)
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

    def persist_categories(
        self, owner_account_id: str, body: bytes, content_type: str | None
    ) -> ServiceResponse:
        self.calls.append(("persist_categories", owner_account_id, body, content_type))
        return self._response


class CategoryUseCasesTests(unittest.TestCase):
    def test_list_categories_forwards_owner(self):
        gateway = _CatalogGateway()

        result = list_categories(gateway, "acc-1")

        self.assertEqual(gateway.calls, [("list_categories", "acc-1")])
        self.assertEqual(result.status_code, 200)

    def test_persist_categories_forwards_owner_and_body_verbatim(self):
        gateway = _CatalogGateway()
        body = b'[{"id":"c1","name":"Ropa","order":1}]'

        persist_categories(gateway, "acc-1", body, "application/json")

        self.assertEqual(
            gateway.calls,
            [("persist_categories", "acc-1", body, "application/json")],
        )

    def test_response_status_and_body_are_propagated(self):
        gateway = _CatalogGateway(
            response=ServiceResponse(status_code=422, body={"error": "datos_invalidos"})
        )

        result = persist_categories(gateway, "acc-1", b"[]", "application/json")

        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.body, {"error": "datos_invalidos"})
