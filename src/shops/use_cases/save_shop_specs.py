from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import AccountApiGateway


def save_shop_specs(
    gateway: AccountApiGateway,
    context: AccountRequestContext,
    body: bytes,
    content_type: str | None,
    query_string: str,
) -> ServiceResponse:
    return gateway.save_shop_specs(context, body, content_type, query_string)
