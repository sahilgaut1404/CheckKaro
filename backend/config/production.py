"""Settings for the single-site Render deployment."""
import os
from psycopg.conninfo import conninfo_to_dict

_params = conninfo_to_dict(os.environ["DATABASE_URL"])
for key, field in {"DB_HOST":"host", "DB_USER":"user", "DB_PASSWORD":"password", "DB_NAME":"dbname"}.items():
    os.environ[key] = _params[field]
os.environ["DB_PORT"] = _params.get("port", "5432")
os.environ["DEBUG"] = "False"

from .settings import *  # noqa: E402,F403

DEBUG = False
ALLOWED_HOSTS = [os.environ["RENDER_EXTERNAL_HOSTNAME"]]
CSRF_TRUSTED_ORIGINS = ["https://" + ALLOWED_HOSTS[0]]
CORS_ALLOWED_ORIGINS = []
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600
DATABASES["default"]["OPTIONS"] = {
    "sslmode": "require",
    "connect_timeout": 12,
    **{k: _params[k] for k in ("channel_binding", "options") if k in _params},
}
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
WHITENOISE_ROOT = BASE_DIR / "web"
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
ROOT_URLCONF = "config.live_urls"
# Per-process limits for this single-worker portfolio deployment.
REST_FRAMEWORK.update({
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon":"30/minute", "user":"90/minute", "chat":"10/minute"},
})

RAZORPAY_TEST_MODE = True
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET")