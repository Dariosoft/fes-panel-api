from django.urls import path

from categories.api.views import PanelCategoryViewSet

urlpatterns = [
    path(
        "",
        PanelCategoryViewSet.as_view({"get": "list", "post": "create"}),
        name="panel-categories",
    ),
    path(
        "/order",
        PanelCategoryViewSet.as_view({"put": "save_order"}),
        name="panel-category-order",
    ),
    path(
        "/<str:category_id>",
        PanelCategoryViewSet.as_view({"put": "update", "delete": "destroy"}),
        name="panel-category",
    ),
]
