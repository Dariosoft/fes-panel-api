import unittest

from common.dtos import (
    AccountIdentityResponse,
    AccountLogout,
    AccountSession,
    ServiceResponse,
)
from common.ports import AccountApiGateway


class FakeAccountApiGateway:
    def get_session(self, fes_session: str | None) -> AccountSession:
        if fes_session:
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

    def logout(self, fes_session: str | None) -> AccountLogout:
        return AccountLogout(
            status_code=200,
            body={"authenticated": False},
            had_active_session=bool(fes_session),
        )

    def get_shop(self, fes_session: str | None) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"name": "Mi tienda"})

    def save_shop(
        self,
        fes_session: str | None,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return ServiceResponse(status_code=200, body={"name": "Mi tienda"})

    def register(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_response()

    def login(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_response(fes_session_cookies=("fes_session=abc; Path=/",))

    def verify_email(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_response(fes_session_cookies=("fes_session=abc; Path=/",))

    def resend_verification(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_response()

    def request_password_reset(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_response()

    def reset_password(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_response(fes_session_cookies=("fes_session=abc; Path=/",))

    def _identity_response(
        self,
        fes_session_cookies: tuple[str, ...] = (),
    ) -> AccountIdentityResponse:
        return AccountIdentityResponse(
            status_code=200,
            body={"ok": True},
            fes_session_cookies=fes_session_cookies,
        )


class AccountApiGatewayTests(unittest.TestCase):
    def test_fake_implements_port(self):
        gateway: AccountApiGateway = FakeAccountApiGateway()
        session = gateway.get_session("token")
        self.assertTrue(session.body["authenticated"])
        logout = gateway.logout(None)
        self.assertFalse(logout.body["authenticated"])
        self.assertFalse(logout.had_active_session)
        self.assertEqual(gateway.get_shop("token").status_code, 200)
        self.assertEqual(gateway.save_shop("token", b"{}", "application/json").status_code, 200)
        identity_calls = (
            gateway.register(b"{}", "application/json"),
            gateway.login(b"{}", "application/json"),
            gateway.verify_email(b"{}", "application/json"),
            gateway.resend_verification(b"{}", "application/json"),
            gateway.request_password_reset(b"{}", "application/json"),
            gateway.reset_password(b"{}", "application/json"),
        )
        for response in identity_calls:
            self.assertEqual(response.status_code, 200)
        self.assertEqual(
            gateway.login(b"{}", "application/json").fes_session_cookies,
            ("fes_session=abc; Path=/",),
        )
