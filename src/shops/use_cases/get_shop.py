from common.dtos import AccountRequestContext, ServiceResponse
from common.ports import AccountApiGateway


def get_shop(gateway: AccountApiGateway, context: AccountRequestContext) -> ServiceResponse:
    return gateway.get_shop(context)
