from typing import Any, cast

from common.contracts.account_api import (
    ACCOUNT_LOGIN_PATH,
    ACCOUNT_LOGOUT_PATH,
    ACCOUNT_PASSWORD_FORGOT_PATH,
    ACCOUNT_PASSWORD_RESET_PATH,
    ACCOUNT_REGISTER_PATH,
    ACCOUNT_SESSION_PATH,
    ACCOUNT_SHOP_PATH,
    ACCOUNT_VERIFY_EMAIL_PATH,
    ACCOUNT_VERIFY_EMAIL_RESEND_PATH,
    SESSION_AUTHENTICATED_KEY,
    SESSION_COOKIE_NAME,
    SESSION_ID_KEY,
)
from common.dtos import AccountIdentityResponse, AccountLogout, AccountSession, ServiceResponse
from common.errors import AccountApiUnavailable
from common.http import (
    JsonRequest,
    RemoteServiceError,
    request_json,
    request_json_response,
)


class AccountApiClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    #############################
    #     SessionController     #
    #############################

    def get_session(self, fes_session: str | None) -> AccountSession:
        status_code, response_body = self._request("GET", ACCOUNT_SESSION_PATH, fes_session)
        body = cast(dict[str, Any], response_body)
        account_id = body.get(SESSION_ID_KEY)
        return AccountSession(
            status_code=status_code,
            body=body,
            authenticated=bool(body.get(SESSION_AUTHENTICATED_KEY)),
            account_id=str(account_id) if account_id is not None else None,
        )

    def logout(self, fes_session: str | None) -> AccountLogout:
        status_code, response_body = self._request("POST", ACCOUNT_LOGOUT_PATH, fes_session)
        return AccountLogout(
            status_code=status_code,
            body=cast(dict[str, Any], response_body),
            had_active_session=bool(fes_session),
        )

    #############################
    #       ShopController      #
    #############################

    def get_shop(self, fes_session: str | None) -> ServiceResponse:
        status_code, response_body = self._request("GET", ACCOUNT_SHOP_PATH, fes_session)
        return ServiceResponse(status_code=status_code, body=response_body)

    def save_shop(
        self,
        fes_session: str | None,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        status_code, response_body = self._request(
            "PUT",
            ACCOUNT_SHOP_PATH,
            fes_session,
            body=body,
            content_type=content_type,
        )
        return ServiceResponse(status_code=status_code, body=response_body)

    #############################
    #     IdentityController    #
    #############################

    def register(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_REGISTER_PATH, body, content_type)

    def login(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_LOGIN_PATH, body, content_type)

    def verify_email(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_VERIFY_EMAIL_PATH, body, content_type)

    def resend_verification(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_VERIFY_EMAIL_RESEND_PATH, body, content_type)

    def request_password_reset(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_PASSWORD_FORGOT_PATH, body, content_type)

    def reset_password(
        self,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        return self._identity_request(ACCOUNT_PASSWORD_RESET_PATH, body, content_type)

    #############################
    #         Privates          #
    #############################

    def _identity_request(
        self,
        path: str,
        body: bytes,
        content_type: str | None,
    ) -> AccountIdentityResponse:
        call = JsonRequest(
            "POST",
            path,
            self._timeout_seconds,
            body=body,
            content_type=content_type,
        )
        try:
            response = request_json_response(self._base_url, call)
        except RemoteServiceError as exc:
            raise AccountApiUnavailable from exc
        return AccountIdentityResponse(
            status_code=response.status_code,
            body=response.body,
            fes_session_cookies=_fes_session_cookies(response.set_cookie_headers),
        )

    def _request(
        self,
        method: str,
        path: str,
        fes_session: str | None,
        body: bytes | None = None,
        content_type: str | None = None,
    ):
        headers: dict[str, str] = {}
        if fes_session:
            headers["Cookie"] = f"{SESSION_COOKIE_NAME}={fes_session}"
        call = JsonRequest(
            method,
            path,
            self._timeout_seconds,
            headers,
            body=body,
            content_type=content_type,
        )
        try:
            return request_json(self._base_url, call)
        except RemoteServiceError as exc:
            raise AccountApiUnavailable from exc


def _fes_session_cookies(set_cookie_headers: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        header
        for header in set_cookie_headers
        if header.split("=", 1)[0].strip() == SESSION_COOKIE_NAME
    )
