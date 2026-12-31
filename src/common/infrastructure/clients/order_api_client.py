from common.contracts.order_api import (
    ORDER_SALE_ACCEPT_PATH,
    ORDER_SALE_ITEM_PATH,
    ORDER_SALE_ITEMS_PATH,
    ORDER_SALE_SHIP_PATH,
    ORDER_SALES_PATH,
)
from common.dtos import AccountRequestContext, ServiceResponse
from common.errors import OrderApiUnavailable
from common.http import (
    JsonHttpResponse,
    JsonRequest,
    RemoteServiceError,
    append_raw_query,
    request_json_response,
)
from common.infrastructure.clients.context_forwarding import (
    build_context_headers,
    filter_account_cookie_headers,
)


class OrderApiClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    #############################
    #     SalesController       #
    #############################

    def list_sales(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        path = append_raw_query(ORDER_SALES_PATH, query_string)
        return self._service("GET", path, context)

    def get_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        path = ORDER_SALE_ITEM_PATH.format(order_id=order_id)
        return self._service("GET", append_raw_query(path, query_string), context)

    def accept_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        path = ORDER_SALE_ACCEPT_PATH.format(order_id=order_id)
        return self._service("POST", append_raw_query(path, query_string), context)

    def update_sale_items(
        self,
        context: AccountRequestContext,
        order_id: str,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        path = ORDER_SALE_ITEMS_PATH.format(order_id=order_id)
        response = self._send(
            "PUT",
            append_raw_query(path, query_string),
            build_context_headers(context),
            body=body,
            content_type=content_type,
        )
        return self._service_response(response)

    def ship_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        path = ORDER_SALE_SHIP_PATH.format(order_id=order_id)
        return self._service("POST", append_raw_query(path, query_string), context)

    #############################
    #         Privates          #
    #############################

    def _service(
        self,
        method: str,
        path: str,
        context: AccountRequestContext,
    ) -> ServiceResponse:
        response = self._send(method, path, build_context_headers(context))
        return self._service_response(response)

    @staticmethod
    def _service_response(response: JsonHttpResponse) -> ServiceResponse:
        return ServiceResponse(
            status_code=response.status_code,
            body=response.body,
            set_cookie_headers=filter_account_cookie_headers(response.set_cookie_headers),
        )

    def _send(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes | None = None,
        content_type: str | None = None,
    ) -> JsonHttpResponse:
        call = JsonRequest(
            method,
            path,
            self._timeout_seconds,
            headers,
            body=body,
            content_type=content_type,
        )
        try:
            return request_json_response(self._base_url, call)
        except RemoteServiceError as exc:
            raise OrderApiUnavailable from exc
