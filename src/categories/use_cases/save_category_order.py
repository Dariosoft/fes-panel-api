from common.dtos import ServiceResponse
from common.ports import CatalogApiGateway


def save_category_order(
    catalog_gateway: CatalogApiGateway,
    owner_account_id: str,
    body: bytes,
    content_type: str | None,
) -> ServiceResponse:
    return catalog_gateway.save_category_order(owner_account_id, body, content_type)
