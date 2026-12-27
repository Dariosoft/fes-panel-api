from common.dtos import AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway
from identity.use_cases.identity_request_body import with_panel_return_to


def request_password_reset(
    gateway: AccountApiGateway,
    body: bytes,
    content_type: str | None,
    panel_public_origin: str,
) -> AccountIdentityResponse:
    try:
        forwarded_body, forwarded_content_type = with_panel_return_to(
            body,
            content_type,
            panel_public_origin,
        )
        return gateway.request_password_reset(forwarded_body, forwarded_content_type)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
