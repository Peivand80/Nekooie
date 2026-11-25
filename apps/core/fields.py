"""فیلد رمزنگاری‌شده برای داده‌های حساس (مثل کد ملی) با Fernet (AES-128-CBC + HMAC)."""
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


@lru_cache(maxsize=1)
def _fernet():
    keys = [k.strip() for k in (settings.FIELD_ENCRYPTION_KEY or "").split(",") if k.strip()]
    if not keys:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY تنظیم نشده است.")
    # چند کلید با کاما = امکان چرخش کلید (اولی برای رمزنگاری جدید)
    return MultiFernet([Fernet(k.encode()) for k in keys])


class EncryptedCharField(models.TextField):
    description = "متن رمزنگاری‌شده"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        return _fernet().encrypt(str(value).encode()).decode()

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        try:
            return _fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            return ""

    def to_python(self, value):
        return value
