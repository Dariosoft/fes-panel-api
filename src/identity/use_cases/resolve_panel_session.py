from common.dtos import AccountRequestContext, AccountSession
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway


def resolve_panel_session(
    gateway: AccountApiGateway,
    context: AccountRequestContext,
) -> AccountSession:
    try:
        return gateway.get_session(context)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
