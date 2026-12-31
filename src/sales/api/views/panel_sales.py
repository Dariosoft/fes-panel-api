from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from identity.api.cookies import build_account_request_context
from sales.api.panel_session import PanelSalesSessionGuardMixin
from sales.use_cases import (
    accept_sale,
    get_sale,
    list_sales,
    ship_sale,
    update_sale_items,
)


class PanelSalesViewSet(PanelSalesSessionGuardMixin, ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []

    def list(self, request: Request) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_order(lambda gateway: list_sales(gateway, context, query_string))

    def retrieve(self, request: Request, order_id: str) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_order(
            lambda gateway: get_sale(gateway, context, order_id, query_string)
        )

    def accept(self, request: Request, order_id: str) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_order(
            lambda gateway: accept_sale(gateway, context, order_id, query_string)
        )

    def update_items(self, request: Request, order_id: str) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_order(
            lambda gateway: update_sale_items(
                gateway,
                context,
                order_id,
                request.body,
                request.META.get("CONTENT_TYPE"),
                query_string,
            )
        )

    def ship(self, request: Request, order_id: str) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_order(
            lambda gateway: ship_sale(gateway, context, order_id, query_string)
        )
