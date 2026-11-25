from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False

if SECRET_KEY.startswith("insecure") or len(SECRET_KEY) < 50:  # noqa: F405
    raise ImproperlyConfigured("SECRET_KEY در محیط تولید باید قوی و حداقل ۵۰ کاراکتر باشد.")
try:
    for encryption_key in FIELD_ENCRYPTION_KEY.split(","):  # noqa: F405
        Fernet(encryption_key.strip())
except (TypeError, ValueError) as exc:
    raise ImproperlyConfigured("کلید معتبر Fernet برای FIELD_ENCRYPTION_KEY لازم است.") from exc
if len(HASH_PEPPER) < 32:  # noqa: F405
    raise ImproperlyConfigured("HASH_PEPPER باید یک کلید تصادفی مستقل با حداقل ۳۲ کاراکتر باشد.")

# A public storefront can launch before external providers are approved.
SMS_PROVIDER = env("SMS_PROVIDER", default="disabled")
PAYMENT_GATEWAY = env("PAYMENT_GATEWAY", default="disabled")
if SMS_PROVIDER not in {"disabled", "smsir", "kavenegar"}:
    raise ImproperlyConfigured("SMS_PROVIDER در تولید باید disabled، smsir یا kavenegar باشد.")
if SMS_PROVIDER != "disabled" and (not SMS_API_KEY or not SMS_OTP_TEMPLATE):  # noqa: F405
    raise ImproperlyConfigured("کلید سرویس پیامک و قالب تاییدشدهٔ ورود را وارد کنید.")
if SMS_PROVIDER == "smsir" and not SMS_OTP_TEMPLATE.isdecimal():  # noqa: F405
    raise ImproperlyConfigured("SMS_OTP_TEMPLATE باید شناسه عددی قالب SMS.ir باشد.")
if PAYMENT_GATEWAY not in {"disabled", "zarinpal", "zibal"}:
    raise ImproperlyConfigured("PAYMENT_GATEWAY در تولید باید disabled، zarinpal یا zibal باشد.")
if PAYMENT_GATEWAY != "disabled" and (not PAYMENT_MERCHANT_ID or PAYMENT_SANDBOX):  # noqa: F405
    raise ImproperlyConfigured("برای پرداخت واقعی، پذیرنده معتبر و PAYMENT_SANDBOX=False لازم است.")

# Optional S3-compatible storage persists uploads across deployments and serves
# private bucket objects using expiring HTTPS links.
media_bucket = env("MEDIA_S3_BUCKET", default="")
if media_bucket:
    media_endpoint = urlsplit(env("MEDIA_S3_ENDPOINT"))
    if (media_endpoint.scheme != "https" or not media_endpoint.hostname
            or media_endpoint.path not in {"", "/"} or media_endpoint.username
            or media_endpoint.password or media_endpoint.query or media_endpoint.fragment):
        raise ImproperlyConfigured("MEDIA_S3_ENDPOINT باید آدرس HTTPS سرویس ذخیره‌سازی باشد.")
    media_origin = f"https://{media_endpoint.netloc}"
    STORAGES["default"] = {  # noqa: F405
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": media_bucket,
            "access_key": env("MEDIA_S3_ACCESS_KEY"),
            "secret_key": env("MEDIA_S3_SECRET_KEY"),
            "region_name": env("MEDIA_S3_REGION"),
            "endpoint_url": media_origin,
            "addressing_style": "path",
            "signature_version": "s3v4",
            "file_overwrite": False,
            "location": "media",
        },
    }
    for directive in ("img-src", "media-src"):
        CSP_POLICY[directive].append(media_origin)  # noqa: F405

# ---------------------------------------------------- HTTPS / cookies
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "__Host-nksid"
CSRF_COOKIE_NAME = "__Host-nkcsrf"
USE_X_FORWARDED_HOST = False

# ---------------------------------------------------- email & errors
EMAIL_CONFIG = env.email_url("EMAIL_URL", default="consolemail://")
vars().update(EMAIL_CONFIG)
ADMINS = [tuple(a.split(":")) for a in env.list("ADMINS", default=[]) if ":" in a]
SERVER_EMAIL = env("SERVER_EMAIL", default="noreply@localhost")

# Container logs go to stdout/stderr. File logging remains opt-in on a VM.
log_file = env("LOG_FILE", default="")
if log_file:
    LOGGING["handlers"]["file"] = {  # noqa: F405
        "class": "logging.handlers.RotatingFileHandler",
        "filename": log_file,
        "maxBytes": 10 * 1024 * 1024,
        "backupCount": 10,
        "formatter": "std",
        "filters": ["mask_pii"],
    }
    LOGGING["root"]["handlers"] = ["console", "file"]  # noqa: F405
    LOGGING["loggers"]["nekooie"]["handlers"] = ["console", "file"]  # noqa: F405
