from typing import Protocol

from common.dtos import AccountRequestContext, ServiceResponse


class OrderApiGateway(Protocol):
    def list_sales(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        """List sales for the session account."""

    def get_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        """Fetch a sale for the session account."""

    def accept_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        """Accept a sale for the session account."""

    def update_sale_items(
        self,
        context: AccountRequestContext,
        order_id: str,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        """Update the items of a sale for the session account."""

    def ship_sale(
        self,
        context: AccountRequestContext,
        order_id: str,
        query_string: str = "",
    ) -> ServiceResponse:
        """Mark a sale as shipped for the session account."""
