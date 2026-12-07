import importlib.util
import os
import dj_database_url
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from mongoengine import connect

# ------------------------
# Base directory
# ------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

# ------------------------
# Load env (local vs prod vs Render)
# ------------------------
ENV = os.getenv("ENV", "local")  # local | prod

if os.environ.get("RENDER"):
    # Render uses dashboard env vars only
    pass
elif ENV == "prod":
    load_dotenv(BASE_DIR / ".env_prod")
else:
    load_dotenv(BASE_DIR / ".env_local")

SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:8000")
PORT = int(os.getenv("PORT", 8000))

# ------------------------
# Core settings
# ------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "unsafe-local-secret")
DEBUG = os.getenv("DEBUG", "True") == "True"

if not DEBUG and SECRET_KEY in (
    "",
    "unsafe-local-secret",
    "put-strong-secret-here",
    "django-insecure-change-this",
):
    raise RuntimeError("A strong SECRET_KEY environment variable is required when DEBUG=False.")

# ------------------------
# Allowed hosts (env-based + Render auto-hostname)
# ------------------------
def _normalize_host(raw: str) -> str:
    h = raw.strip()
    if "://" in h:
        h = h.split("://", 1)[1]
    h = h.split("/", 1)[0]
    return h.strip()


ALLOWED_HOSTS = [
    _normalize_host(h)
    for h in os.getenv("ALLOWED_HOSTS", "").split(",")
    if _normalize_host(h)
]
_render_hostname = _normalize_host(os.getenv("RENDER_EXTERNAL_HOSTNAME", ""))
if _render_hostname and _render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_hostname)

# ------------------------
# MongoDB connection (MongoEngine)
# ------------------------
MONGO_ENV = (os.getenv("MONGO_ENV", "local") or "local").strip().lower()  # local | atlas

if MONGO_ENV == "atlas":
    MONGO_URI = (os.getenv("MONGO_ATLAS_URI") or "").strip()
else:
    MONGO_URI = (os.getenv("MONGO_LOCAL_URI") or os.getenv("MONGO_ATLAS_URI") or "").strip()

MONGO_SERVER_SELECTION_TIMEOUT_MS = int(
    os.getenv("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")
)
MONGO_CONNECT_TIMEOUT_MS = int(os.getenv("MONGO_CONNECT_TIMEOUT_MS", "5000"))
MONGO_SOCKET_TIMEOUT_MS = int(os.getenv("MONGO_SOCKET_TIMEOUT_MS", "10000"))

if MONGO_URI:
    connect(
        host=MONGO_URI,
        alias="default",
        serverSelectionTimeoutMS=MONGO_SERVER_SELECTION_TIMEOUT_MS,
        connectTimeoutMS=MONGO_CONNECT_TIMEOUT_MS,
        socketTimeoutMS=MONGO_SOCKET_TIMEOUT_MS,
    )
else:
    print("❗ No MongoDB URI found. Set MONGO_LOCAL_URI or MONGO_ATLAS_URI in env.")

# ------------------------
# Installed apps
# ------------------------
INSTALLED_APPS = [
    # Django default
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Optional utils
    "django_extensions",
    # Third-party
    "corsheaders",
    "rest_framework",
    # Your apps
    "accounts",
    "tenants",
    "products",
    "sales",
    "reports",
    "customers",
]

# ------------------------
# Middleware
# ------------------------
MIDDLEWARE = [
    "config.middleware.RequestCorrelationMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.middleware.MaintenanceModeMiddleware",
    "config.middleware.TenantScopingMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# ------------------------
# URLs / WSGI
# ------------------------
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# ------------------------
# Templates
# ------------------------
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ------------------------
# Database: PostgreSQL in production, SQLite locally
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

# ------------------------
# Password validation
# ------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ------------------------
# Internationalization
# ------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Kolkata")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"


MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Whitenoise
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }
}

# ------------------------
# REST Framework
# ------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}
if not DEBUG:
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
        "rest_framework.renderers.JSONRenderer",
    ]

# ------------------------
# CORS + CSRF (env-based)
# ------------------------
CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
CSRF_TRUSTED_ORIGINS = os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")

CORS_ALLOWED_ORIGINS = [
    o.strip().rstrip("/") for o in CORS_ALLOWED_ORIGINS if o.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip().rstrip("/") for o in CSRF_TRUSTED_ORIGINS if o.strip()
]

CORS_ALLOW_CREDENTIALS = True

CORS_ALLOW_METHODS = [
    "DELETE",
    "GET",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
]

CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "idempotency-key",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-request-id",
    "x-requested-with",
    "x-tenant-id",
]

# ------------------------
# JWT settings
# ------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "1"))),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ------------------------
# Razorpay
# ------------------------
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

# ------------------------
# Email (env-based provider selection: resend | smtp | console | locmem)
# ------------------------
def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


_EMAIL_PROVIDER_BACKENDS = {
    "resend": "accounts.services.email_backends.ResendEmailBackend",
    "smtp": "django.core.mail.backends.smtp.EmailBackend",
    "console": "django.core.mail.backends.console.EmailBackend",
    "locmem": "django.core.mail.backends.locmem.EmailBackend",
}

def resolve_email_backend(email_provider: str = "", explicit_backend: str = "") -> tuple[str, str]:
    provider = (email_provider or "").strip().lower()
    backend_override = (explicit_backend or "").strip()
    if provider in _EMAIL_PROVIDER_BACKENDS:
        return provider, _EMAIL_PROVIDER_BACKENDS[provider]
    if backend_override:
        inferred = next(
            (name for name, path in _EMAIL_PROVIDER_BACKENDS.items() if path == backend_override),
            provider or "custom",
        )
        return inferred, backend_override
    return "smtp", _EMAIL_PROVIDER_BACKENDS["smtp"]


EMAIL_PROVIDER, EMAIL_BACKEND = resolve_email_backend(
    os.getenv("EMAIL_PROVIDER") or "",
    os.getenv("EMAIL_BACKEND") or "",
)

RESEND_API_KEY = (os.getenv("RESEND_API_KEY") or "").strip()
RESEND_API_URL = (os.getenv("RESEND_API_URL") or "https://api.resend.com/emails").strip()

EMAIL_HOST = (os.getenv("EMAIL_HOST") or "smtp.gmail.com").strip()
EMAIL_PORT = int((os.getenv("EMAIL_PORT") or "587").strip())
EMAIL_USE_SSL = _env_bool("EMAIL_USE_SSL", False)
EMAIL_USE_TLS = _env_bool("EMAIL_USE_TLS", not EMAIL_USE_SSL)
EMAIL_TIMEOUT = int((os.getenv("EMAIL_TIMEOUT") or "10").strip())

EMAIL_HOST_USER = (os.getenv("EMAIL_HOST_USER") or "").strip()
EMAIL_HOST_PASSWORD = (os.getenv("EMAIL_HOST_PASSWORD") or "").strip()
EMAIL_ALLOW_UNAUTHENTICATED_SMTP = _env_bool("EMAIL_ALLOW_UNAUTHENTICATED_SMTP", False)
DEFAULT_FROM_EMAIL = (
    os.getenv("DEFAULT_FROM_EMAIL") or ""
).strip() or EMAIL_HOST_USER or "noreply@example.com"
ADMIN_EMAIL = (
    os.getenv("ADMIN_EMAIL") or ""
).strip() or EMAIL_HOST_USER or "admin@example.com"
SMS_DELIVERY_PROVIDER = (os.getenv("SMS_DELIVERY_PROVIDER") or "").strip() or None

# ------------------------
# Proxy & Phase 2B / 2C Self-Service Onboarding, OTP, Google OAuth & Entitlements
# ------------------------
TRUSTED_PROXY_COUNT = max(0, int((os.getenv("TRUSTED_PROXY_COUNT") or "0").strip()))
TRUSTED_PROXY_HEADER = (os.getenv("TRUSTED_PROXY_HEADER") or "").strip()
GOOGLE_OAUTH_CLIENT_ID = (os.getenv("GOOGLE_OAUTH_CLIENT_ID") or "").strip()
GOOGLE_OAUTH_ALLOWED_CLIENT_IDS = [
    cid.strip()
    for cid in (os.getenv("GOOGLE_OAUTH_ALLOWED_CLIENT_IDS") or "").split(",")
    if cid.strip()
]
if GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_ID not in GOOGLE_OAUTH_ALLOWED_CLIENT_IDS:
    GOOGLE_OAUTH_ALLOWED_CLIENT_IDS.insert(0, GOOGLE_OAUTH_CLIENT_ID)

OTP_EMAIL_TTL_MINUTES = int(os.getenv("OTP_EMAIL_TTL_MINUTES", "10"))
OTP_PHONE_TTL_MINUTES = int(os.getenv("OTP_PHONE_TTL_MINUTES", "5"))
OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
OTP_DISPATCH_LOCK_TTL_SECONDS = int(os.getenv("OTP_DISPATCH_LOCK_TTL_SECONDS", "30"))
GOOGLE_NONCE_TTL_SECONDS = int(os.getenv("GOOGLE_NONCE_TTL_SECONDS", "300"))
TRIAL_DURATION_DAYS = int(os.getenv("TRIAL_DURATION_DAYS", "14"))
ENFORCE_SUBSCRIPTION_LIMITS = os.getenv("ENFORCE_SUBSCRIPTION_LIMITS", "False").lower() == "true"

# ------------------------
# Bot Protection / CAPTCHA (additive V1.0 readiness)
# ------------------------
CAPTCHA_ENABLED = _env_bool("CAPTCHA_ENABLED", False)
CAPTCHA_PROVIDER = (os.getenv("CAPTCHA_PROVIDER") or "turnstile").strip().lower()
CAPTCHA_SECRET_KEY = (os.getenv("CAPTCHA_SECRET_KEY") or "").strip()
CAPTCHA_SITE_KEY = (os.getenv("CAPTCHA_SITE_KEY") or "").strip()
CAPTCHA_VERIFY_URL = (os.getenv("CAPTCHA_VERIFY_URL") or "").strip()
CAPTCHA_TIMEOUT = max(1, int((os.getenv("CAPTCHA_TIMEOUT") or "5").strip()))

# ------------------------
# Structured Logging (SM8)
# ------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "structured": {
            "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "structured",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("LOG_LEVEL", "INFO"),
    },
}

# ------------------------
# Cache & Shared Rate Limiting
# ------------------------
REDIS_URL = (os.getenv("REDIS_URL") or "").strip()
CACHE_BACKEND_MODE = (os.getenv("CACHE_BACKEND_MODE") or "").strip().lower()
DJANGO_DB_CACHE_TABLE = (os.getenv("DJANGO_DB_CACHE_TABLE") or "django_shared_cache").strip()

if REDIS_URL:
    if not importlib.util.find_spec("redis"):
        raise RuntimeError(
            "REDIS_URL is configured but the 'redis' package is not installed."
        )
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
    SHARED_RATE_LIMIT_BACKEND = "redis"
elif CACHE_BACKEND_MODE == "locmem":
    if not DEBUG:
        raise RuntimeError(
            "CACHE_BACKEND_MODE=locmem cannot be used as a shared cache when DEBUG=False."
        )
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "billing-local-dev",
        }
    }
    SHARED_RATE_LIMIT_BACKEND = "locmem"
elif (
    not DEBUG
    or CACHE_BACKEND_MODE == "database"
    or os.getenv("USE_DB_CACHE", "").strip().lower() == "true"
):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": DJANGO_DB_CACHE_TABLE,
        }
    }
    SHARED_RATE_LIMIT_BACKEND = "database"
else:
    # Single-process fallback strictly for local development (DEBUG=True).
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "billing-local-dev",
        }
    }
    SHARED_RATE_LIMIT_BACKEND = "locmem"

IS_SHARED_CACHE = SHARED_RATE_LIMIT_BACKEND in ("redis", "database")

# Trusted reverse-proxy hop count for client IP extraction (1 behind Render edge proxy)
TRUSTED_PROXY_COUNT = int(
    os.getenv("TRUSTED_PROXY_COUNT", "1" if os.getenv("RENDER") else "0")
)
TRUSTED_PROXY_HEADER = (os.getenv("TRUSTED_PROXY_HEADER") or "").strip()

# If you want strict mode like your reference, uncomment:
# if EMAIL_BACKEND != "django.core.mail.backends.console.EmailBackend":
#     if not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD:
#         raise RuntimeError("❌ Email credentials not loaded from .env")
