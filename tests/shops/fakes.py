from common.dtos import (
    AccountIdentityResponse,
    AccountLogout,
    AccountSession,
    ServiceResponse,
)


class FakeShopGateway:
    def __init__(
        self,
        response: ServiceResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self._response = response or ServiceResponse(status_code=200, body={})
        self._error = error
        self.calls: list[tuple] = []

    def get_session(self, fes_session: str | None) -> AccountSession:
        raise AssertionError("get_session should not be called")

    def logout(self, fes_session: str | None) -> AccountLogout:
        raise AssertionError("logout should not be called")

    def get_shop(self, fes_session: str | None) -> ServiceResponse:
        self.calls.append(("get_shop", fes_session))
        if self._error:
            raise self._error
        return self._response

    def save_shop(
        self,
        fes_session: str | None,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        self.calls.append(("save_shop", fes_session, body, content_type))
        if self._error:
            raise self._error
        return self._response

    def register(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        raise AssertionError("register should not be called")

    def login(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        raise AssertionError("login should not be called")

    def verify_email(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        raise AssertionError("verify_email should not be called")

    def resend_verification(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        raise AssertionError("resend_verification should not be called")

    def request_password_reset(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        raise AssertionError("request_password_reset should not be called")

    def reset_password(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        raise AssertionError("reset_password should not be called")
