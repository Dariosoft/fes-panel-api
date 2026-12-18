from common.dtos import ServiceResponse
from common.ports import CatalogApiGateway


def persist_categories(
    catalog_gateway: CatalogApiGateway,
    owner_account_id: str,
    body: bytes,
    content_type: str | None,
) -> ServiceResponse:
    return catalog_gateway.persist_categories(owner_account_id, body, content_type)
