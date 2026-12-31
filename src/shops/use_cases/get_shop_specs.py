from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import AccountApiGateway


def get_shop_specs(
    gateway: AccountApiGateway,
    context: AccountRequestContext,
    query_string: str,
) -> ServiceResponse:
    return gateway.get_shop_specs(context, query_string)
