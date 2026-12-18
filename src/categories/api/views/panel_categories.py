from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from categories.api.panel_session import PanelCategorySessionGuardMixin
from categories.use_cases import list_categories, persist_categories


class PanelCategoryViewSet(PanelCategorySessionGuardMixin, ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []

    def list(self, request: Request) -> Response:
        return self._forward(lambda gateway: list_categories(gateway, self.owner_account_id))

    def persist(self, request: Request) -> Response:
        return self._forward(
            lambda gateway: persist_categories(
                gateway,
                self.owner_account_id,
                request.body,
                request.META.get("CONTENT_TYPE"),
            )
        )
