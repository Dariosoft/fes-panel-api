from dataclasses import dataclass

from common.dtos.account_request_context import AccountRequestContext


@dataclass(frozen=True)
class AccountIdentityRequest:
    body: bytes
    content_type: str | None
    context: AccountRequestContext
