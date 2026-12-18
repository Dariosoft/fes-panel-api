from django.test import SimpleTestCase
from django.urls import resolve

from analytics.api.views import PanelAnalyticsMetricsView, PanelAnalyticsTimelineView
from categories.api.views import PanelCategoryViewSet
from common.health.views import live, ready
from notifications.api.views import PanelFeedView
from shops.api.views import PanelShopView


class PanelCategoryUrlTests(SimpleTestCase):
    def test_category_collection_routes(self):
        match = resolve("/panel/categories")

        self.assertIs(match.func.cls, PanelCategoryViewSet)
        self.assertEqual(match.func.actions["get"], "list")

    def test_category_persist_route(self):
        match = resolve("/panel/categories/persist")

        self.assertIs(match.func.cls, PanelCategoryViewSet)
        self.assertEqual(match.func.actions["put"], "persist")
        self.assertEqual(match.kwargs, {})

    def test_existing_routes_are_preserved(self):
        self.assertEqual(resolve("/panel/identity/session").url_name, "panel-session")
        self.assertEqual(resolve("/panel/catalog/products").url_name, "panel-catalog-products")
        self.assertEqual(resolve("/panel/shop").url_name, "panel-shop")
        self.assertIs(resolve("/panel/shop").func.cls, PanelShopView)
        self.assertIs(
            resolve("/panel/analytics/timeline").func.view_class,
            PanelAnalyticsTimelineView,
        )
        self.assertIs(
            resolve("/panel/analytics/metrics").func.view_class,
            PanelAnalyticsMetricsView,
        )
        self.assertIs(resolve("/panel/notifications/feed").func.view_class, PanelFeedView)

    def test_health_routes_are_preserved(self):
        self.assertEqual(resolve("/health/live").func, live)
        self.assertEqual(resolve("/health/ready").func, ready)
