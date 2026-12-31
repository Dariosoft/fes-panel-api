from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway


def list_sales(
    gateway: OrderApiGateway,
    context: AccountRequestContext,
    query_string: str,
) -> ServiceResponse:
    return gateway.list_sales(context, query_string)
