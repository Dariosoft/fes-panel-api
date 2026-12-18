from django.urls import path

from categories.api.views import PanelCategoryViewSet

urlpatterns = [
    path(
        "",
        PanelCategoryViewSet.as_view({"get": "list"}),
        name="panel-categories",
    ),
    path(
        "/persist",
        PanelCategoryViewSet.as_view({"put": "persist"}),
        name="panel-categories-persist",
    ),
]
