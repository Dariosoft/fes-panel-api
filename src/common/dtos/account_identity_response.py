from dataclasses import dataclass

from common.json_types import JsonBody


@dataclass(frozen=True)
class AccountIdentityResponse:
    status_code: int
    body: JsonBody
    fes_session_cookies: tuple[str, ...] = ()
