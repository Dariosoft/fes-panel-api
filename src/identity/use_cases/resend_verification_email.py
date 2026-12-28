from common.dtos import AccountIdentityRequest, AccountIdentityResponse
from common.errors import AccountApiUnavailable
from common.ports import AccountApiGateway
from identity.use_cases.identity_request_body import with_panel_return_to


def resend_verification_email(
    gateway: AccountApiGateway,
    request: AccountIdentityRequest,
    panel_public_origin: str,
) -> AccountIdentityResponse:
    try:
        forwarded_body, forwarded_content_type = with_panel_return_to(
            request.body,
            request.content_type,
            panel_public_origin,
        )
        forwarded_request = AccountIdentityRequest(
            body=forwarded_body,
            content_type=forwarded_content_type,
            context=request.context,
        )
        return gateway.resend_verification(forwarded_request)
    except AccountApiUnavailable:
        raise
    except Exception as exc:
        raise AccountApiUnavailable from exc
