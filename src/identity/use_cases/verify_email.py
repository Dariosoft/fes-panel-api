from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway


def verify_email(
    gateway: AccountApiGateway,
    request: AccountIdentityRequest,
) -> AccountIdentityResponse:
    try:
        return gateway.verify_email(request)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
