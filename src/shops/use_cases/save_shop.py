from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import AccountApiGateway


def save_shop(
    gateway: AccountApiGateway,
    context: AccountRequestContext,
    body: bytes,
    content_type: str | None,
) -> ServiceResponse:
    return gateway.save_shop(context, body, content_type)
