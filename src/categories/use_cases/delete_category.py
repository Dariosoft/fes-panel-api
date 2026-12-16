from common.dtos import ServiceResponse
from common.ports import CatalogApiGateway


def delete_category(
    catalog_gateway: CatalogApiGateway,
    owner_account_id: str,
    category_id: str,
) -> ServiceResponse:
    return catalog_gateway.delete_category(owner_account_id, category_id)
