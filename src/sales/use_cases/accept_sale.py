from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway


def accept_sale(
    gateway: OrderApiGateway,
    context: AccountRequestContext,
    order_id: str,
    query_string: str,
) -> ServiceResponse:
    return gateway.accept_sale(context, order_id, query_string)
