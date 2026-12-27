from common.dtos import AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway


def reset_password(
    gateway: AccountApiGateway,
    body: bytes,
    content_type: str | None,
) -> AccountIdentityResponse:
    try:
        return gateway.reset_password(body, content_type)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
