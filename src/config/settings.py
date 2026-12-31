import os

from corsheaders.defaults import default_headers

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "unsafe-local-development-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host.strip() for host in os.environ.get("ALLOWED_HOSTS", "*").split(",")]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = int(
    os.environ.get("DATA_UPLOAD_MAX_MEMORY_SIZE", str(110 * 1024 * 1024))
)

ACCOUNT_API_BASE_URL = os.environ.get(
    "ACCOUNT_API_BASE_URL",
    "http://account-api.apps.svc.cluster.local:8080",
).rstrip("/")
ACCOUNTS_PUBLIC_BASE_URL = os.environ.get(
    "ACCOUNTS_PUBLIC_BASE_URL",
    ACCOUNT_API_BASE_URL,
).rstrip("/")
PANEL_PUBLIC_ORIGIN = os.environ.get("PANEL_PUBLIC_ORIGIN", "http://localhost:5174").rstrip("/")
SESSION_COOKIE_DOMAIN = os.environ.get("SESSION_COOKIE_DOMAIN") or None
ACCOUNT_API_TIMEOUT_SECONDS = float(os.environ.get("ACCOUNT_API_TIMEOUT_SECONDS", "5"))
ORDER_API_BASE_URL = os.environ.get(
    "ORDER_API_BASE_URL",
    "http://order-api.apps.svc.cluster.local:8080",
).rstrip("/")
ORDER_API_TIMEOUT_SECONDS = float(os.environ.get("ORDER_API_TIMEOUT_SECONDS", "5"))
CATALOG_API_BASE_URL = os.environ.get(
    "CATALOG_API_BASE_URL",
    "http://catalog-api.apps.svc.cluster.local:8080",
).rstrip("/")
CATALOG_API_TIMEOUT_SECONDS = float(os.environ.get("CATALOG_API_TIMEOUT_SECONDS", "5"))
ANALYTICS_API_BASE_URL = os.environ.get(
    "ANALYTICS_API_BASE_URL",
    "http://analytics-api.apps.svc.cluster.local:8080",
).rstrip("/")
ANALYTICS_API_TIMEOUT_SECONDS = float(os.environ.get("ANALYTICS_API_TIMEOUT_SECONDS", "5"))
NOTIFICATIONS_API_BASE_URL = os.environ.get(
    "NOTIFICATIONS_API_BASE_URL",
    "http://notifications-api.apps.svc.cluster.local:8080",
).rstrip("/")

INSTALLED_APPS = [
    "corsheaders",
    "rest_framework",
    "identity",
    "catalog",
    "categories",
    "shops",
    "sales",
    "analytics",
    "notifications",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]
TEMPLATES = []
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [PANEL_PUBLIC_ORIGIN]
CORS_ALLOW_HEADERS = [*default_headers, "x-xsrf-token"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
