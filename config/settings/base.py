"""
تنظیمات پایه پروژه طلای نکویی.
همه مقادیر حساس از فایل .env خوانده می‌شوند.
"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

SECRET_KEY = env("SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
SITE_URL = env("SITE_URL", default="http://localhost:8000").rstrip("/")
ADMIN_URL = env("ADMIN_URL", default="manage-nk/")
ADMIN_ALLOWED_IPS = env.list("ADMIN_ALLOWED_IPS", default=[])
ADMIN_REQUIRE_2FA = env.bool("ADMIN_REQUIRE_2FA", default=False)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    # third party
    "axes",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_ckeditor_5",
    # local
    "apps.core",
    "apps.accounts",
    "apps.pricing",
    "apps.shop",
    "apps.appointments",
    "apps.payments",
    "apps.invoices",
    "apps.blog",
    "apps.chatbot",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "apps.core.middleware.AdminAccessMiddleware",
    "apps.core.rollout.LaunchAvailabilityMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site_context",
                "apps.core.rollout.availability",
            ],
        },
    },
]

# ------------------------------------------------------------------ DB
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="nekooie"),
        "USER": env("POSTGRES_USER", default="nekooie_app"),
        "PASSWORD": env("POSTGRES_PASSWORD", default=""),
        "HOST": env("POSTGRES_HOST", default="127.0.0.1"),
        "PORT": env("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": env.int("DB_CONN_MAX_AGE", default=60),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "sslmode": env("POSTGRES_SSLMODE", default="prefer"),
            "connect_timeout": 5,
            # هر کوئری بیش از ۱۵ ثانیه لغو شود (جلوگیری از قفل طولانی)
            "options": "-c statement_timeout=15000 -c timezone=UTC",
        },
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------ cache
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient", "IGNORE_EXCEPTIONS": False},
        "KEY_PREFIX": "nk",
    }
}
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"

# ------------------------------------------------------------------ auth
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# django-axes: قفل پس از ۵ تلاش ناموفق برای ۱ ساعت (ادمین)
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_USERNAME_FORM_FIELD = "username"

# ------------------------------------------------------------------ i18n
LANGUAGE_CODE = "fa"
LANGUAGES = [("fa", "فارسی")]
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

# ------------------------------------------------------------------ static/media
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 500
FILE_UPLOAD_PERMISSIONS = 0o640
MAX_IMAGE_UPLOAD_MB = 5
MAX_VIDEO_UPLOAD_MB = 200

# ------------------------------------------------------------------ security (base)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8  # ۸ ساعت
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Content-Security-Policy (توسط apps.core.middleware اعمال می‌شود)
CSP_POLICY = {
    "default-src": ["'self'"],
    "script-src": ["'self'"],
    "style-src": ["'self'", "'unsafe-inline'"],  # CKEditor نیاز دارد
    "img-src": ["'self'", "data:", "blob:", "https://trustseal.enamad.ir"],  # نماد اینماد
    "font-src": ["'self'", "data:"],
    "media-src": ["'self'"],
    "frame-src": ["https://www.aparat.com"],  # ویدیوهای آپارات در مجله
    "connect-src": ["'self'"],
    "form-action": ["'self'", "https://payment.zarinpal.com", "https://sandbox.zarinpal.com",
                    "https://gateway.zibal.ir"],
    "frame-ancestors": ["'none'"],
    "base-uri": ["'self'"],
    "object-src": ["'none'"],
}

# رمزنگاری فیلدها
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", default="")
HASH_PEPPER = env("HASH_PEPPER", default="dev-pepper")

# ------------------------------------------------------------------ celery
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/1")
CELERY_RESULT_BACKEND = None
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 120
CELERY_BEAT_SCHEDULE = {
    "fetch-prices-every-minute": {"task": "apps.pricing.tasks.fetch_prices", "schedule": 60.0},
    "expire-unpaid-orders": {"task": "apps.shop.tasks.expire_unpaid_orders", "schedule": 60.0},
    "purge-old-otps": {"task": "apps.accounts.tasks.purge_old_otps", "schedule": 3600.0},
    "appointment-reminders": {"task": "apps.appointments.tasks.send_reminders", "schedule": 900.0},
}

# ------------------------------------------------------------------ business integrations
SMS_PROVIDER = env("SMS_PROVIDER", default="console")
SMS_API_KEY = env("SMS_API_KEY", default="")
SMS_OTP_TEMPLATE = env("SMS_OTP_TEMPLATE", default="nekooie-otp")
SMS_NOTIFY_TEMPLATE = env("SMS_NOTIFY_TEMPLATE", default="nekooie-notify")
SMS_OTP_PARAM = env("SMS_OTP_PARAM", default="CODE")
SMS_PRICE_ALERT_TEMPLATE = env("SMS_PRICE_ALERT_TEMPLATE", default="")
SMS_PRICE_ALERT_PARAM = env("SMS_PRICE_ALERT_PARAM", default="PRICE")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@localhost")

KYC_PROVIDER = env("KYC_PROVIDER", default="local")
KYC_API_KEY = env("KYC_API_KEY", default="")

PAYMENT_GATEWAY = env("PAYMENT_GATEWAY", default="dummy")
PAYMENT_MERCHANT_ID = env("PAYMENT_MERCHANT_ID", default="")
PAYMENT_SANDBOX = env.bool("PAYMENT_SANDBOX", default=True)

CHATBOT_LLM_URL = env("CHATBOT_LLM_URL", default="")
CHATBOT_LLM_KEY = env("CHATBOT_LLM_KEY", default="")
CHATBOT_LLM_MODEL = env("CHATBOT_LLM_MODEL", default="")

OTP_LENGTH = 6
OTP_TTL_SECONDS = 120
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_SECONDS = 90

# ------------------------------------------------------------------ CKEditor 5
CKEDITOR_5_FILE_UPLOAD_PERMISSION = "staff"
CKEDITOR_5_UPLOAD_FILE_TYPES = ["jpeg", "jpg", "png", "webp"]
CKEDITOR_5_MAX_FILE_SIZE = 5
CKEDITOR_5_CONFIGS = {
    "default": {
        "language": "fa",
        "toolbar": ["heading", "|", "bold", "italic", "link", "bulletedList", "numberedList",
                    "blockQuote", "insertTable", "imageUpload", "mediaEmbed", "|", "undo", "redo"],
        "image": {"toolbar": ["imageTextAlternative", "|", "imageStyle:alignLeft",
                              "imageStyle:alignRight", "imageStyle:alignCenter"]},
        "table": {"contentToolbar": ["tableColumn", "tableRow", "mergeTableCells"]},
    }
}

# ------------------------------------------------------------------ logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"mask_pii": {"()": "apps.core.logging_filters.MaskPIIFilter"}},
    "formatters": {"std": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "std", "filters": ["mask_pii"]},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "nekooie": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
