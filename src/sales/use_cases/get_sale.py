from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway


def get_sale(
    gateway: OrderApiGateway,
    context: AccountRequestContext,
    order_id: str,
    query_string: str,
) -> ServiceResponse:
    return gateway.get_sale(context, order_id, query_string)
