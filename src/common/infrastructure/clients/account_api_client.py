from typing import Any, cast

from common.contracts.account_api import (
    ACCOUNT_LOGIN_PATH,
    ACCOUNT_LOGOUT_PATH,
    ACCOUNT_PASSWORD_FORGOT_PATH,
    ACCOUNT_PASSWORD_RESET_PATH,
    ACCOUNT_REGISTER_PATH,
    ACCOUNT_SESSION_PATH,
    ACCOUNT_SHOP_PATH,
    ACCOUNT_SHOP_SPECS_PATH,
    ACCOUNT_VERIFY_EMAIL_PATH,
    ACCOUNT_VERIFY_EMAIL_RESEND_PATH,
    SESSION_AUTHENTICATED_KEY,
    SESSION_COOKIE_NAME,
    SESSION_ID_KEY,
)
from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
    AccountSession,
    ServiceResponse,
)
from common.errors import AccountApiUnavailable
from common.http import (
    JsonHttpResponse,
    JsonRequest,
    RemoteServiceError,
    append_raw_query,
    request_json_response,
)
from common.infrastructure.clients.context_forwarding import (
    build_context_headers,
    filter_account_cookie_headers,
)


class AccountApiClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    #############################
    #     SessionController     #
    #############################

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        response = self._send("GET", ACCOUNT_SESSION_PATH, build_context_headers(context))
        body = cast(dict[str, Any], response.body)
        account_id = body.get(SESSION_ID_KEY)
        return AccountSession(
            status_code=response.status_code,
            body=body,
            authenticated=bool(body.get(SESSION_AUTHENTICATED_KEY)),
            account_id=str(account_id) if account_id is not None else None,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        response = self._send("POST", ACCOUNT_LOGOUT_PATH, build_context_headers(context))
        return AccountLogout(
            status_code=response.status_code,
            body=cast(dict[str, Any], response.body),
            had_active_session=context.cookie_value(SESSION_COOKIE_NAME) is not None,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    #############################
    #       ShopController      #
    #############################

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        response = self._send("GET", ACCOUNT_SHOP_PATH, build_context_headers(context))
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    def save_shop(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        response = self._send(
            "PUT",
            ACCOUNT_SHOP_PATH,
            build_context_headers(context),
            body=body,
            content_type=content_type,
        )
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    #############################
    #     ShopSpecsController   #
    #############################

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        path = append_raw_query(ACCOUNT_SHOP_SPECS_PATH, query_string)
        response = self._send("GET", path, build_context_headers(context))
        return self._service_response(response)

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        path = append_raw_query(ACCOUNT_SHOP_SPECS_PATH, query_string)
        response = self._send(
            "PUT",
            path,
            build_context_headers(context),
            body=body,
            content_type=content_type,
        )
        return self._service_response(response)

    #############################
    #     IdentityController    #
    #############################

    def register(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_REGISTER_PATH, request)

    def login(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_LOGIN_PATH, request)

    def verify_email(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_VERIFY_EMAIL_PATH, request)

    def resend_verification(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_VERIFY_EMAIL_RESEND_PATH, request)

    def request_password_reset(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_PASSWORD_FORGOT_PATH, request)

    def reset_password(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_PASSWORD_RESET_PATH, request)

    #############################
    #         Privates          #
    #############################

    def _identity_request(
        self,
        path: str,
        request: AccountIdentityRequest,
    ) -> AccountIdentityResponse:
        response = self._send(
            "POST",
            path,
            build_context_headers(request.context),
            body=request.body,
            content_type=request.content_type,
        )
        return AccountIdentityResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    @staticmethod
    def _service_response(response: JsonHttpResponse) -> ServiceResponse:
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    def _send(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None = None,
        content_type: str | None = None,
    ) -> JsonHttpResponse:
        call = JsonRequest(
            method,
            path,
            self._timeout_seconds,
            headers,
            body=body,
            content_type=content_type,
        )
        try:
            return request_json_response(self._base_url, call)
        except RemoteServiceError as exc:
            raise AccountApiUnavailable from exc
