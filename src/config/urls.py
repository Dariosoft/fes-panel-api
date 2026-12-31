from django.urls import include, path

from common.health.views import live, ready

urlpatterns = [
    path("panel/identity/", include("identity.api.urls")),
    path("panel/catalog/", include("catalog.api.urls")),
    path("panel/categories", include("categories.api.urls")),
    path("panel/shop", include("shops.api.urls")),
    path("panel/sales", include("sales.api.urls")),
    path("panel/analytics/", include("analytics.api.urls")),
    path("panel/notifications/", include("notifications.api.urls")),
    path("health/live", live),
    path("health/ready", ready),
]
