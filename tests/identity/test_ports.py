import unittest

from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
    AccountSession,
    ServiceResponse,
)
from common.ports import AccountApiGateway


class FakeAccountApiGateway:
    def get_session(self, context: AccountRequestContext) -> AccountSession:
        if context.cookie_value("fes_session"):
            return AccountSession(
                status_code=200,
                body={"authenticated": True, "id": "1", "email": "a@b.c", "name": "A"},
                authenticated=True,
                account_id="1",
            )
        return AccountSession(
            status_code=200,
            body={"authenticated": False},
            authenticated=False,
            account_id=None,
        )

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        return AccountLogout(
            status_code=200,
            body={"authenticated": False},
            had_active_session=bool(context.cookie_value("fes_session")),
        )

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"name": "Mi tienda"})

    def save_shop(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"name": "Mi tienda"})

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"id": "spec-1"})

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"id": "spec-1"})

    def register(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response()

    def login(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response(
            set_cookie_headers=(
                "fes_session=abc; Path=/",
                "XSRF-TOKEN=csrf; Path=/",
            )
        )

    def verify_email(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response(set_cookie_headers=("fes_session=abc; Path=/",))

    def resend_verification(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response()

    def request_password_reset(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response()

    def reset_password(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_response(set_cookie_headers=("fes_session=abc; Path=/",))

    def _identity_response(
        self,
        set_cookie_headers: tuple[str, ...] = (),
    ) -> AccountIdentityResponse:
        return AccountIdentityResponse(
            status_code=200,
            body={"ok": True},
            set_cookie_headers=set_cookie_headers,
        )


class AccountApiGatewayTests(unittest.TestCase):
    def test_fake_implements_port(self):
        gateway: AccountApiGateway = FakeAccountApiGateway()
        session = gateway.get_session(AccountRequestContext.from_session("token"))
        self.assertTrue(session.body["authenticated"])
        logout = gateway.logout(AccountRequestContext())
        self.assertFalse(logout.body["authenticated"])
        self.assertFalse(logout.had_active_session)
        shop_context = AccountRequestContext.from_session("token")
        self.assertEqual(gateway.get_shop(shop_context).status_code, 200)
        self.assertEqual(
            gateway.save_shop(shop_context, b"{}", "application/json").status_code,
            200,
        )
        identity_request = AccountIdentityRequest(
            body=b"{}",
            content_type="application/json",
            context=AccountRequestContext(),
        )
        identity_calls = (
            gateway.register(identity_request),
            gateway.login(identity_request),
            gateway.verify_email(identity_request),
            gateway.resend_verification(identity_request),
            gateway.request_password_reset(identity_request),
            gateway.reset_password(identity_request),
        )
        for response in identity_calls:
            self.assertEqual(response.status_code, 200)
        self.assertEqual(
            gateway.login(identity_request).set_cookie_headers,
            ("fes_session=abc; Path=/", "XSRF-TOKEN=csrf; Path=/"),
        )
