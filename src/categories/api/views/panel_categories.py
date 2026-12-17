from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from categories.api.panel_session import PanelCategorySessionGuardMixin
from categories.use_cases import (
    create_category,
    delete_category,
    list_categories,
    save_category_order,
    update_category,
)


class PanelCategoryViewSet(PanelCategorySessionGuardMixin, ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []

    def list(self, request: Request) -> Response:
        return self._forward(lambda gateway: list_categories(gateway, self.owner_account_id))

    def create(self, request: Request) -> Response:
        return self._forward(
            lambda gateway: create_category(
                gateway,
                self.owner_account_id,
                request.body,
                request.META.get("CONTENT_TYPE"),
            )
        )

    def update(self, request: Request, category_id: str) -> Response:
        return self._forward(
            lambda gateway: update_category(
                gateway,
                self.owner_account_id,
                category_id,
                request.body,
                request.META.get("CONTENT_TYPE"),
            )
        )

    def save_order(self, request: Request) -> Response:
        return self._forward(
            lambda gateway: save_category_order(
                gateway,
                self.owner_account_id,
                request.body,
                request.META.get("CONTENT_TYPE"),
            )
        )

    def destroy(self, request: Request, category_id: str) -> Response:
        return self._forward(
            lambda gateway: delete_category(gateway, self.owner_account_id, category_id)
        )
