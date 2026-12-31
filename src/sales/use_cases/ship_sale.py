from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway


def ship_sale(
    gateway: OrderApiGateway,
    context: AccountRequestContext,
    order_id: str,
    query_string: str,
) -> ServiceResponse:
    return gateway.ship_sale(context, order_id, query_string)
