from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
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

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        raise AssertionError("get_session should not be called")

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        raise AssertionError("logout should not be called")

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        self.calls.append(("get_shop", context))
        if self._error:
            raise self._error
        return self._response

    def save_shop(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        self.calls.append(("save_shop", context, body, content_type))
        if self._error:
            raise self._error
        return self._response

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("get_shop_specs", context, query_string))
        if self._error:
            raise self._error
        return self._response

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("save_shop_specs", context, body, content_type, query_string))
        if self._error:
            raise self._error
        return self._response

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
