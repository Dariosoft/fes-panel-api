ACCOUNT_REGISTER_PATH = "/accounts/register"
ACCOUNT_LOGIN_PATH = "/accounts/login"
ACCOUNT_VERIFY_EMAIL_PATH = "/accounts/verify-email"
ACCOUNT_VERIFY_EMAIL_RESEND_PATH = "/accounts/verify-email/resend"
ACCOUNT_PASSWORD_FORGOT_PATH = "/accounts/password/forgot"
ACCOUNT_PASSWORD_RESET_PATH = "/accounts/password/reset"
ACCOUNT_LOGIN_GOOGLE_PATH = "/accounts/login/google"
ACCOUNT_LOGOUT_PATH = "/accounts/logout"
ACCOUNT_SESSION_PATH = "/accounts/session"
ACCOUNT_SHOP_PATH = "/accounts/shop"

RETURN_TO_PARAM = "return_to"

SESSION_COOKIE_NAME = "fes_session"
CSRF_COOKIE_NAME = "XSRF-TOKEN"
CSRF_HEADER_NAME = "X-XSRF-TOKEN"
ACCOUNT_COOKIE_NAMES = (SESSION_COOKIE_NAME, CSRF_COOKIE_NAME)
SESSION_AUTHENTICATED_KEY = "authenticated"
SESSION_ID_KEY = "id"
