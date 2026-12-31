from common.contracts.account_api import ACCOUNT_COOKIE_NAMES, CSRF_HEADER_NAME
from common.dtos import AccountRequestContext


def build_context_headers(context: AccountRequestContext) -> dict[str, str]:
    headers: dict[str, str] = {}
    if context.cookies:
        headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in context.cookies)
    if context.csrf_token:
        headers[CSRF_HEADER_NAME] = context.csrf_token
    return headers


def filter_account_cookie_headers(
    set_cookie_headers: tuple[str, ...],
) -> tuple[str, ...]:
    return tuple(
        header
        for header in set_cookie_headers
        if header.split("=", 1)[0].strip() in ACCOUNT_COOKIE_NAMES
    )
