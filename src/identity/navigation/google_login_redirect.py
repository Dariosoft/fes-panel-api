from urllib.parse import urlencode

from common.contracts.account_api import ACCOUNT_LOGIN_GOOGLE_PATH, RETURN_TO_PARAM
from identity.navigation.panel_return_to import build_panel_return_to


def build_google_login_redirect_url(
    account_api_base_url: str,
    panel_public_origin: str,
    return_to: str | None = None,
) -> str:
    base = account_api_base_url.rstrip("/")
    target = build_panel_return_to(panel_public_origin, return_to)
    query = urlencode({RETURN_TO_PARAM: target})
    return f"{base}{ACCOUNT_LOGIN_GOOGLE_PATH}?{query}"
