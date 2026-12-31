from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.api.cookies import build_account_request_context
from shops.api.panel_session import PanelShopSpecsSessionGuardMixin
from shops.use_cases import get_shop_specs, save_shop_specs


class PanelShopSpecsView(PanelShopSpecsSessionGuardMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request: Request) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_account(lambda gateway: get_shop_specs(gateway, context, query_string))

    def put(self, request: Request) -> Response:
        context = build_account_request_context(request)
        query_string = request.META.get("QUERY_STRING", "")
        return self._forward_account(
            lambda gateway: save_shop_specs(
                gateway,
                context,
                request.body,
                request.META.get("CONTENT_TYPE"),
                query_string,
            )
        )
