from typing import Any, cast

from common.contracts.account_api import (
    ACCOUNT_COOKIE_NAMES,
    ACCOUNT_LOGIN_PATH,
    ACCOUNT_LOGOUT_PATH,
    ACCOUNT_PASSWORD_FORGOT_PATH,
    ACCOUNT_PASSWORD_RESET_PATH,
    ACCOUNT_REGISTER_PATH,
    ACCOUNT_SESSION_PATH,
    ACCOUNT_SHOP_PATH,
    ACCOUNT_VERIFY_EMAIL_PATH,
    ACCOUNT_VERIFY_EMAIL_RESEND_PATH,
    CSRF_HEADER_NAME,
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
    request_json_response,
)


class AccountApiClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    #############################
    #     SessionController     #
    #############################

    def get_session(self, context: AccountRequestContext) -> AccountSession:
        response = self._send("GET", ACCOUNT_SESSION_PATH, _context_headers(context))
        body = cast(dict[str, Any], response.body)
        account_id = body.get(SESSION_ID_KEY)
        return AccountSession(
            status_code=response.status_code,
            body=body,
            authenticated=bool(body.get(SESSION_AUTHENTICATED_KEY)),
            account_id=str(account_id) if account_id is not None else None,
            set_cookie_headers=_account_cookie_headers(response.set_cookie_headers),
        )

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        response = self._send("POST", ACCOUNT_LOGOUT_PATH, _context_headers(context))
        return AccountLogout(
            status_code=response.status_code,
            body=cast(dict[str, Any], response.body),
            had_active_session=context.cookie_value(SESSION_COOKIE_NAME) is not None,
            set_cookie_headers=_account_cookie_headers(response.set_cookie_headers),
        )

    #############################
    #       ShopController      #
    #############################

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        response = self._send("GET", ACCOUNT_SHOP_PATH, _context_headers(context))
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=_account_cookie_headers(response.set_cookie_headers),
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
            _context_headers(context),
            body=body,
            content_type=content_type,
        )
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=_account_cookie_headers(response.set_cookie_headers),
        )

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
            _context_headers(request.context),
            body=request.body,
            content_type=request.content_type,
        )
        return AccountIdentityResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=_account_cookie_headers(response.set_cookie_headers),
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


def _context_headers(context: AccountRequestContext) -> dict[str, str]:
    headers: dict[str, str] = {}
    if context.cookies:
        headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in context.cookies)
    if context.csrf_token:
        headers[CSRF_HEADER_NAME] = context.csrf_token
    return headers


def _account_cookie_headers(set_cookie_headers: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        header
        for header in set_cookie_headers
        if header.split("=", 1)[0].strip() in ACCOUNT_COOKIE_NAMES
    )
