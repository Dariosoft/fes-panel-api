from django.urls import path

from identity.api.views import (
    GoogleLoginRedirectView,
    PanelIdentityViewSet,
    PanelSessionViewSet,
)

urlpatterns = [
    path("login/google", GoogleLoginRedirectView.as_view(), name="panel-login-google"),
    path(
        "register",
        PanelIdentityViewSet.as_view({"post": "register"}),
        name="panel-identity-register",
    ),
    path(
        "login",
        PanelIdentityViewSet.as_view({"post": "login"}),
        name="panel-identity-login",
    ),
    path(
        "verify-email",
        PanelIdentityViewSet.as_view({"post": "verify_email"}),
        name="panel-identity-verify-email",
    ),
    path(
        "verify-email/resend",
        PanelIdentityViewSet.as_view({"post": "resend_verification"}),
        name="panel-identity-verify-email-resend",
    ),
    path(
        "password/forgot",
        PanelIdentityViewSet.as_view({"post": "forgot_password"}),
        name="panel-identity-password-forgot",
    ),
    path(
        "password/reset",
        PanelIdentityViewSet.as_view({"post": "reset_password"}),
        name="panel-identity-password-reset",
    ),
    path(
        "session",
        PanelSessionViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="panel-session",
    ),
]
