from django.urls import path

from shops.api.views import PanelShopSpecsView, PanelShopView

urlpatterns = [
    path("", PanelShopView.as_view(), name="panel-shop"),
    path("/specs", PanelShopSpecsView.as_view(), name="panel-shop-specs"),
]
