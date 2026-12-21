"""Production Django settings for PharmaTrack."""

from config.env import get_list_env, require_env, validate_production_secret

from .base import *  # noqa: F401, F403

DEBUG = False

SECRET_KEY = validate_production_secret(require_env("DJANGO_SECRET_KEY"))

CORS_ALLOWED_ORIGINS = get_list_env("CORS_ALLOWED_ORIGINS")

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
