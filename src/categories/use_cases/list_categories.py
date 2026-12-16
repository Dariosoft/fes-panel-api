from common.dtos import ServiceResponse
from common.ports import CatalogApiGateway


def list_categories(
    catalog_gateway: CatalogApiGateway,
    owner_account_id: str,
) -> ServiceResponse:
    return catalog_gateway.list_categories(owner_account_id)
