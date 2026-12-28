from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from common.contracts.account_api import ACCOUNT_COOKIE_NAMES, SESSION_COOKIE_NAME


@dataclass(frozen=True)
class AccountRequestContext:
    cookies: tuple[tuple[str, str], ...] = ()
    csrf_token: str | None = None

    @classmethod
    def from_cookies(
        cls,
        cookies: Mapping[str, str],
        csrf_token: str | None = None,
    ) -> AccountRequestContext:
        forwarded = tuple((name, cookies[name]) for name in ACCOUNT_COOKIE_NAMES if name in cookies)
        return cls(cookies=forwarded, csrf_token=csrf_token)

    @classmethod
    def from_session(cls, fes_session: str | None) -> AccountRequestContext:
        if not fes_session:
            return cls()
        return cls(cookies=((SESSION_COOKIE_NAME, fes_session),))

    def cookie_value(self, name: str) -> str | None:
        for cookie_name, value in self.cookies:
            if cookie_name == name:
                return value
        return None
