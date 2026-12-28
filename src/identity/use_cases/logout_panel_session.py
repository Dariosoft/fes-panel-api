from common.dtos import AccountRequestContext
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway
from identity.dtos import LogoutPanelSessionResult


def logout_panel_session(
    gateway: AccountApiGateway,
    context: AccountRequestContext,
) -> LogoutPanelSessionResult:
    try:
        result = gateway.logout(context)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc

    return LogoutPanelSessionResult(
        status_code=result.status_code,
        body=result.body,
        set_cookie_headers=result.set_cookie_headers,
    )
