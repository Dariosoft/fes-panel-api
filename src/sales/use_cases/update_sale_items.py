from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import OrderApiGateway


def update_sale_items(
    gateway: OrderApiGateway,
    context: AccountRequestContext,
    order_id: str,
    body: bytes,
    content_type: str | None,
    query_string: str,
) -> ServiceResponse:
    return gateway.update_sale_items(context, order_id, body, content_type, query_string)
