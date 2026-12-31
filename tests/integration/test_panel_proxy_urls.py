from urllib.parse import parse_qs, urlparse

from django.test import SimpleTestCase, override_settings
from django.urls import resolve
from rest_framework.test import APIClient

from analytics.api.views import PanelAnalyticsMetricsView, PanelAnalyticsTimelineView
from catalog.api.views import PanelCatalogProductViewSet
from categories.api.views import PanelCategoryViewSet
from common.health.views import live, ready
from identity.api.views import (
    GoogleLoginRedirectView,
    PanelIdentityViewSet,
    PanelSessionViewSet,
)
from notifications.api.views import PanelFeedView
from sales.api.views import PanelSalesViewSet
from shops.api.views import PanelShopSpecsView, PanelShopView


class PanelProxyUrlTests(SimpleTestCase):
    def test_analytics_routes(self):
        timeline = resolve("/panel/analytics/timeline")
        metrics = resolve("/panel/analytics/metrics")

        self.assertIs(timeline.func.view_class, PanelAnalyticsTimelineView)
        self.assertIs(metrics.func.view_class, PanelAnalyticsMetricsView)

    def test_notifications_feed_route(self):
        match = resolve("/panel/notifications/feed")

        self.assertIs(match.func.view_class, PanelFeedView)

    def test_catalog_route_preserved(self):
        match = resolve("/panel/catalog/products")

        self.assertIs(match.func.cls, PanelCatalogProductViewSet)
        self.assertEqual(match.url_name, "panel-catalog-products")

    def test_categories_route_preserved(self):
        match = resolve("/panel/categories")

        self.assertIs(match.func.cls, PanelCategoryViewSet)
        self.assertEqual(match.func.actions["get"], "list")

    def test_shop_route_preserved(self):
        match = resolve("/panel/shop")

        self.assertIs(match.func.cls, PanelShopView)
        self.assertEqual(match.url_name, "panel-shop")

    def test_shop_specs_route_resolves_to_shop_specs_view(self):
        match = resolve("/panel/shop/specs")

        self.assertIs(match.func.view_class, PanelShopSpecsView)
        self.assertEqual(match.url_name, "panel-shop-specs")

    def test_sales_routes_resolve_to_sales_viewset_actions(self):
        routes = (
            ("/panel/sales", "panel-sales", {"get": "list"}),
            ("/panel/sales/o1", "panel-sale", {"get": "retrieve"}),
            ("/panel/sales/o1/accept", "panel-sale-accept", {"post": "accept"}),
            ("/panel/sales/o1/items", "panel-sale-items", {"put": "update_items"}),
            ("/panel/sales/o1/ship", "panel-sale-ship", {"post": "ship"}),
        )
        for path, name, actions in routes:
            with self.subTest(path=path):
                match = resolve(path)
                self.assertIs(match.func.cls, PanelSalesViewSet)
                self.assertEqual(match.func.actions, actions)
                self.assertEqual(match.url_name, name)

    def test_identity_post_routes_resolve_to_panel_identity_viewset(self):
        routes = (
            ("/panel/identity/register", "register"),
            ("/panel/identity/login", "login"),
            ("/panel/identity/verify-email", "verify_email"),
            ("/panel/identity/verify-email/resend", "resend_verification"),
            ("/panel/identity/password/forgot", "forgot_password"),
            ("/panel/identity/password/reset", "reset_password"),
        )
        for path, action in routes:
            with self.subTest(path=path):
                match = resolve(path)
                self.assertIs(match.func.cls, PanelIdentityViewSet)
                self.assertEqual(match.func.actions, {"post": action})

    def test_existing_identity_routes_are_preserved(self):
        google = resolve("/panel/identity/login/google")
        self.assertIs(google.func.view_class, GoogleLoginRedirectView)
        self.assertEqual(google.url_name, "panel-login-google")

        session = resolve("/panel/identity/session")
        self.assertIs(session.func.cls, PanelSessionViewSet)
        self.assertEqual(session.func.actions, {"get": "retrieve", "delete": "destroy"})
        self.assertEqual(session.url_name, "panel-session")

    def test_health_routes_are_preserved(self):
        self.assertIs(resolve("/health/live").func, live)
        self.assertIs(resolve("/health/ready").func, ready)

        client = APIClient()
        live_response = client.get("/health/live")
        ready_response = client.get("/health/ready")
        self.assertEqual(live_response.status_code, 200)
        self.assertEqual(live_response.json(), {"status": "live"})
        self.assertEqual(ready_response.status_code, 200)
        self.assertEqual(ready_response.json(), {"status": "ready"})

    @override_settings(
        PANEL_PUBLIC_ORIGIN="https://panel.example.com",
        ACCOUNTS_PUBLIC_BASE_URL="https://accounts.example.com",
        CORS_ALLOWED_ORIGINS=["https://panel.example.com"],
        CORS_ALLOW_CREDENTIALS=True,
    )
    def test_google_login_redirect_preserves_safe_return_to_and_cors_preflight(self):
        client = APIClient()
        redirect = client.get(
            "/panel/identity/login/google",
            {"return_to": "/catalog?page=2"},
        )
        self.assertIn(redirect.status_code, (302, 303))
        parsed = urlparse(redirect["Location"])
        self.assertEqual(parsed.netloc, "accounts.example.com")
        self.assertEqual(parsed.path, "/accounts/login/google")
        self.assertEqual(
            parse_qs(parsed.query)["return_to"],
            ["https://panel.example.com/catalog?page=2"],
        )

        for path in (
            "/panel/identity/register",
            "/panel/identity/login",
            "/panel/identity/verify-email",
            "/panel/identity/verify-email/resend",
            "/panel/identity/password/forgot",
            "/panel/identity/password/reset",
        ):
            with self.subTest(path=path):
                preflight = client.options(
                    path,
                    HTTP_ORIGIN="https://panel.example.com",
                    HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                    HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type, x-xsrf-token",
                )
                self.assertEqual(preflight.status_code, 200)
                self.assertEqual(
                    preflight["Access-Control-Allow-Origin"],
                    "https://panel.example.com",
                )
                self.assertEqual(preflight["Access-Control-Allow-Credentials"], "true")
                allowed_headers = {
                    header.strip().lower()
                    for header in preflight["Access-Control-Allow-Headers"].split(",")
                }
                self.assertIn("content-type", allowed_headers)
                self.assertIn("x-xsrf-token", allowed_headers)

    @override_settings(
        PANEL_PUBLIC_ORIGIN="https://panel.example.com",
        CORS_ALLOWED_ORIGINS=["https://panel.example.com"],
        CORS_ALLOW_CREDENTIALS=True,
    )
    def test_proxy_preflight_cors_with_credentials_covers_new_routes(self):
        client = APIClient()
        routes = (
            ("/panel/shop/specs", "GET"),
            ("/panel/shop/specs", "PUT"),
            ("/panel/sales", "GET"),
            ("/panel/sales/o1", "GET"),
            ("/panel/sales/o1/accept", "POST"),
            ("/panel/sales/o1/items", "PUT"),
            ("/panel/sales/o1/ship", "POST"),
        )
        for path, method in routes:
            with self.subTest(path=path, method=method):
                preflight = client.options(
                    path,
                    HTTP_ORIGIN="https://panel.example.com",
                    HTTP_ACCESS_CONTROL_REQUEST_METHOD=method,
                    HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type, x-xsrf-token",
                )
                self.assertEqual(preflight.status_code, 200)
                self.assertEqual(
                    preflight["Access-Control-Allow-Origin"],
                    "https://panel.example.com",
                )
                self.assertEqual(preflight["Access-Control-Allow-Credentials"], "true")
                allowed_headers = {
                    header.strip().lower()
                    for header in preflight["Access-Control-Allow-Headers"].split(",")
                }
                self.assertIn("content-type", allowed_headers)
                self.assertIn("x-xsrf-token", allowed_headers)
