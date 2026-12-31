from django.urls import path

from sales.api.views import PanelSalesViewSet

urlpatterns = [
    path(
        "",
        PanelSalesViewSet.as_view({"get": "list"}),
        name="panel-sales",
    ),
    path(
        "/<str:order_id>",
        PanelSalesViewSet.as_view({"get": "retrieve"}),
        name="panel-sale",
    ),
    path(
        "/<str:order_id>/accept",
        PanelSalesViewSet.as_view({"post": "accept"}),
        name="panel-sale-accept",
    ),
    path(
        "/<str:order_id>/items",
        PanelSalesViewSet.as_view({"put": "update_items"}),
        name="panel-sale-items",
    ),
    path(
        "/<str:order_id>/ship",
        PanelSalesViewSet.as_view({"post": "ship"}),
        name="panel-sale-ship",
    ),
]
