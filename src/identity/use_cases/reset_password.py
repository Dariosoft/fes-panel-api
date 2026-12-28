from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway


def reset_password(
    gateway: AccountApiGateway,
    request: AccountIdentityRequest,
) -> AccountIdentityResponse:
    try:
        return gateway.reset_password(request)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
