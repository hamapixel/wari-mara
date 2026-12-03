import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "backend"]
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.staticfiles",
    "rest_framework", "accounts", "core", "organizations", "platform_admin", "subscriptions",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.PrivateApiCacheControl",
    "config.portal_sessions.PortalCookies",
    "config.portal_sessions.PortalSessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ["POSTGRES_DB"],
    "USER": os.environ["POSTGRES_USER"],
    "PASSWORD": os.environ["POSTGRES_PASSWORD"],
    "HOST": os.environ.get("POSTGRES_HOST", "db"),
    "PORT": "5432",
    "OPTIONS": {"connect_timeout": 3},
}}
REDIS_URL = os.environ["REDIS_URL"]
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Bamako"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher", "django.contrib.auth.hashers.PBKDF2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
}

# Same-origin browser requests pass through the local Vite proxy.
CSRF_TRUSTED_ORIGINS = ["http://localhost:8050", "http://127.0.0.1:8050"]
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
# HTTPS-only cookies must be enabled in the future production configuration.
DATA_UPLOAD_MAX_MEMORY_SIZE = 32 * 1024

# Development fallback only. Production must use a dedicated high-entropy stable secret.
AUTH_FACTOR_KEY = os.environ.get("AUTH_FACTOR_KEY") or SECRET_KEY
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 8
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "warimara@example.invalid")
AUTH_MAIL_ENABLED = bool(EMAIL_HOST and EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)

# Separate stable high-entropy secret for platform administrator TOTP.
PLATFORM_FACTOR_KEY = os.environ.get("PLATFORM_FACTOR_KEY", "")


# Production is opt-in via explicit HTTPS origin and dedicated secrets.
if not DEBUG:
    from urllib.parse import urlsplit
    from django.core.exceptions import ImproperlyConfigured

    origin = os.environ.get("PUBLIC_ORIGIN", "")
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment or parsed.port not in (None, 443)):
        raise ImproperlyConfigured("PUBLIC_ORIGIN must be an HTTPS origin without a path.")
    keys = [SECRET_KEY, os.environ.get("AUTH_FACTOR_KEY", ""), PLATFORM_FACTOR_KEY]
    if any(len(key) < 50 or "dev-only" in key.lower() or "development" in key.lower() for key in keys) or len(set(keys)) != 3:
        raise ImproperlyConfigured("Three distinct stable secrets of at least 50 characters are required.")
    if len(DATABASES["default"]["PASSWORD"]) < 24 or "dev-only" in DATABASES["default"]["PASSWORD"]:
        raise ImproperlyConfigured("A dedicated PostgreSQL password of at least 24 characters is required.")
    ALLOWED_HOSTS = [parsed.hostname, "localhost", "127.0.0.1", "backend"]
    CSRF_TRUSTED_ORIGINS = [origin]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "warimara_session"
    CSRF_COOKIE_NAME = "warimara_csrf"
    # Backend is private; the production gateway replaces this header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 86400
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"
