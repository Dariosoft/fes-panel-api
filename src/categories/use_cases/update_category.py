from common.dtos import ServiceResponse
from common.ports import CatalogApiGateway


def update_category(
    catalog_gateway: CatalogApiGateway,
    owner_account_id: str,
    category_id: str,
    body: bytes,
    content_type: str | None,
) -> ServiceResponse:
    return catalog_gateway.update_category(
        owner_account_id,
        category_id,
        body,
        content_type,
    )
