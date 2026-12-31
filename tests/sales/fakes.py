from common.dtos import AccountRequestContext, ServiceResponse


class FakeOrderGateway:
    def __init__(
        self,
        response: ServiceResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self._response = response or ServiceResponse(status_code=200, body={})
        self._error = error
        self.calls: list[tuple] = []

    def list_sales(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("list_sales", context, query_string))
        if self._error:
            raise self._error
        return self._response

    def get_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("get_sale", context, order_id, query_string))
        if self._error:
            raise self._error
        return self._response

    def accept_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("accept_sale", context, order_id, query_string))
        if self._error:
            raise self._error
        return self._response

    def update_sale_items(
        self,
        context: AccountRequestContext,
        order_id: str,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(
            ("update_sale_items", context, order_id, body, content_type, query_string)
        )
        if self._error:
            raise self._error
        return self._response

    def ship_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        self.calls.append(("ship_sale", context, order_id, query_string))
        if self._error:
            raise self._error
        return self._response
