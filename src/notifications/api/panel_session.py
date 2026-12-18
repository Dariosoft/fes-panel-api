from common.infrastructure import build_account_api_gateway, build_notifications_api_gateway
from common.panel_session import PanelSessionGuardMixin
from common.ports import AccountApiGateway, NotificationsApiGateway


class PanelNotificationsSessionGuardMixin(PanelSessionGuardMixin):
    account_id_attribute = "tenant_id"
    unauthenticated_body = {
        "error": "no_autenticado",
        "message": "Debes iniciar sesión para consultar las notificaciones.",
    }

    def _session_gateway(self) -> AccountApiGateway:
        return build_account_api_gateway()

    def _notifications_gateway(self) -> NotificationsApiGateway:
        return build_notifications_api_gateway()
