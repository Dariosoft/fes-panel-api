from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway


def login_account(
    gateway: AccountApiGateway,
    request: AccountIdentityRequest,
) -> AccountIdentityResponse:
    try:
        return gateway.login(request)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
