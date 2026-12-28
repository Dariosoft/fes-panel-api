from django.conf import settings
from django.http import HttpRequest, HttpResponse

from common.contracts.account_api import (
    ACCOUNT_COOKIE_NAMES,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME,
)
from common.dtos import AccountRequestContext
from identity.domain.constants import (
    SESSION_COOKIE_EXPIRES_PAST,
    SESSION_COOKIE_PATH,
    SESSION_COOKIE_SAMESITE,
)


def build_account_request_context(request: HttpRequest) -> AccountRequestContext:
    return AccountRequestContext.from_cookies(
        request.COOKIES,
        request.headers.get(CSRF_HEADER_NAME),
    )


def clear_session_cookie(response: HttpResponse) -> None:
    response.set_cookie(
        SESSION_COOKIE_NAME,
        value="",
        max_age=0,
        expires=SESSION_COOKIE_EXPIRES_PAST,
        path=SESSION_COOKIE_PATH,
        domain=settings.SESSION_COOKIE_DOMAIN,
        secure=bool(getattr(settings, "SESSION_COOKIE_SECURE", False)),
        httponly=True,
        samesite=SESSION_COOKIE_SAMESITE,
    )


def clear_csrf_cookie(response: HttpResponse) -> None:
    # The CSRF cookie must stay readable by JavaScript so frontends can send X-XSRF-TOKEN.
    response.set_cookie(  # NOSONAR
        CSRF_COOKIE_NAME,
        value="",
        max_age=0,
        expires=SESSION_COOKIE_EXPIRES_PAST,
        path=SESSION_COOKIE_PATH,
        domain=settings.SESSION_COOKIE_DOMAIN,
        secure=bool(getattr(settings, "SESSION_COOKIE_SECURE", False)),
        httponly=False,
        samesite=SESSION_COOKIE_SAMESITE,
    )


def propagate_account_cookies(
    response: HttpResponse,
    set_cookie_headers: tuple[str, ...],
) -> None:
    for cookie_header in set_cookie_headers:
        cookie_name = cookie_header.split("=", 1)[0].strip()
        if cookie_name in ACCOUNT_COOKIE_NAMES:
            response.cookies.load(cookie_header)


def apply_logout_cookies(
    response: HttpResponse,
    set_cookie_headers: tuple[str, ...],
) -> None:
    propagate_account_cookies(response, set_cookie_headers)
    if not _has_cookie_header(set_cookie_headers, SESSION_COOKIE_NAME):
        clear_session_cookie(response)
    if not _has_cookie_header(set_cookie_headers, CSRF_COOKIE_NAME):
        clear_csrf_cookie(response)


def _has_cookie_header(set_cookie_headers: tuple[str, ...], cookie_name: str) -> bool:
    return any(header.split("=", 1)[0].strip() == cookie_name for header in set_cookie_headers)
