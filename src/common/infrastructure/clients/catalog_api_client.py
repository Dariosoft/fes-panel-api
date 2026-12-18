from urllib.parse import urlencode

from common.contracts.catalog_api import (
    CATALOG_CATEGORIES_PATH,
    CATALOG_CATEGORY_ITEM_PATH,
    CATALOG_CATEGORY_ORDER_PATH,
    CATALOG_PRODUCT_ITEM_PATH,
    CATALOG_PRODUCT_PUBLISH_PATH,
    CATALOG_PRODUCT_UNPUBLISH_PATH,
    CATALOG_PRODUCTS_PATH,
    CATALOG_PUBLISH_PATH,
    NAME_QUERY_PARAM,
    OWNER_ACCOUNT_ID_QUERY_PARAM,
)
from common.dtos import ServiceResponse
from common.errors import CatalogApiUnavailable
from common.http import JsonRequest, RemoteServiceError, request_json


class CatalogApiClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    #############################
    #      ProductController    #
    #############################

    def list_products(self, owner_account_id: str, name: str | None = None) -> ServiceResponse:
        return self._send("GET", CATALOG_PRODUCTS_PATH, owner_account_id, name=name)

    def create_product(
        self,
        owner_account_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return self._send("POST", CATALOG_PRODUCTS_PATH, owner_account_id, body, content_type)

    def update_product(
        self,
        owner_account_id: str,
        product_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        path = CATALOG_PRODUCT_ITEM_PATH.format(product_id=product_id)
        return self._send("PUT", path, owner_account_id, body, content_type)

    def delete_product(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        path = CATALOG_PRODUCT_ITEM_PATH.format(product_id=product_id)
        return self._send("DELETE", path, owner_account_id)

    #############################
    #    PublicationController  #
    #############################

    def publish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        path = CATALOG_PRODUCT_PUBLISH_PATH.format(product_id=product_id)
        return self._send("POST", path, owner_account_id)

    def unpublish(self, owner_account_id: str, product_id: str) -> ServiceResponse:
        path = CATALOG_PRODUCT_UNPUBLISH_PATH.format(product_id=product_id)
        return self._send("POST", path, owner_account_id)

    def publish_catalog(
        self,
        owner_account_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return self._send("POST", CATALOG_PUBLISH_PATH, owner_account_id, body, content_type)

    #############################
    #     CategoryController    #
    #############################

    def list_categories(self, owner_account_id: str) -> ServiceResponse:
        return self._send("GET", CATALOG_CATEGORIES_PATH, owner_account_id)

    def create_category(
        self,
        owner_account_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return self._send("POST", CATALOG_CATEGORIES_PATH, owner_account_id, body, content_type)

    def update_category(
        self,
        owner_account_id: str,
        category_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        path = CATALOG_CATEGORY_ITEM_PATH.format(category_id=category_id)
        return self._send("PUT", path, owner_account_id, body, content_type)

    def save_category_order(
        self,
        owner_account_id: str,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        return self._send("PUT", CATALOG_CATEGORY_ORDER_PATH, owner_account_id, body, content_type)

    def delete_category(self, owner_account_id: str, category_id: str) -> ServiceResponse:
        path = CATALOG_CATEGORY_ITEM_PATH.format(category_id=category_id)
        return self._send("DELETE", path, owner_account_id)

    #############################
    #         Privates          #
    #############################

    def _send(
        self,
        method: str,
        path: str,
        owner_account_id: str,
        body: bytes | None = None,
        content_type: str | None = None,
        name: str | None = None,
    ) -> ServiceResponse:
        call = JsonRequest(
            method=method,
            path=self._with_query(path, owner_account_id, name),
            timeout_seconds=self._timeout_seconds,
            body=body,
            content_type=content_type,
        )
        try:
            status_code, response_body = request_json(self._base_url, call)
        except RemoteServiceError as exc:
            raise CatalogApiUnavailable from exc
        return ServiceResponse(status_code=status_code, body=response_body)

    @staticmethod
    def _with_query(path: str, owner_account_id: str, name: str | None) -> str:
        params = {OWNER_ACCOUNT_ID_QUERY_PARAM: owner_account_id}
        if name:
            params[NAME_QUERY_PARAM] = name
        return f"{path}?{urlencode(params)}"
