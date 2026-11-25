"""
لایه ارسال پیامک با قابلیت تعویض سرویس‌دهنده.
پیش از استفاده، قالب (Template) پیامک کد تایید را در پنل سرویس‌دهنده تعریف و تایید کنید.
مستندات: kavenegar.com/rest.html  —  sms.ir/developers
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger("nekooie")
TIMEOUT = 10


class SMSError(Exception):
    pass


class SMSDeliveryUnknown(SMSError):
    """A missing response cannot establish whether the provider accepted the message."""


def valid_template(provider, template):
    value = str(template or '').strip()
    return (value.isascii() and value.isdigit() and int(value) > 0) if provider == 'smsir' else bool(value)


def otp_available():
    provider = settings.SMS_PROVIDER
    if provider == 'console':
        return True  # Production settings reject this development backend at startup.
    return provider in ('smsir', 'kavenegar') and bool(settings.SMS_API_KEY) and valid_template(
        provider, settings.SMS_OTP_TEMPLATE)


class BaseSMS:
    def send_otp(self, mobile: str, code: str) -> None:
        raise NotImplementedError

    def send_template(self, mobile: str, template: str, **tokens) -> None:
        raise NotImplementedError


class DisabledSMS(BaseSMS):
    def send_otp(self, mobile, code):
        raise SMSError('ارسال پیامک فعال نیست.')

    def send_template(self, mobile, template, **tokens):
        raise SMSError('ارسال پیامک فعال نیست.')


class ConsoleSMS(BaseSMS):
    """فقط برای توسعه: کد را در لاگ چاپ می‌کند."""

    def send_otp(self, mobile, code):
        print(f"\n[SMS-DEV] کد تایید برای {mobile}: {code}\n", flush=True)

    def send_template(self, mobile, template, **tokens):
        print(f"[SMS-DEV] {template} → {mobile}: {tokens}", flush=True)


class KavenegarSMS(BaseSMS):
    base = "https://api.kavenegar.com/v1/{key}/verify/lookup.json"

    def _lookup(self, mobile, template, **tokens):
        params = {"receptor": mobile, "template": template}
        # کاوه‌نگار توکن‌ها را با نام token, token2, token3, token10, token20 می‌پذیرد
        params.update({k: str(v).replace(" ", "‌") for k, v in tokens.items()})
        try:
            r = requests.post(self.base.format(key=settings.SMS_API_KEY), data=params, timeout=TIMEOUT)
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            raise SMSDeliveryUnknown("پاسخ معتبر سرویس پیامک دریافت نشد.") from exc
        if data.get("return", {}).get("status") != 200:
            raise SMSError(data.get("return", {}).get("message", "خطای نامشخص"))

    def send_otp(self, mobile, code):
        self._lookup(mobile, settings.SMS_OTP_TEMPLATE, token=code)

    def send_template(self, mobile, template, **tokens):
        self._lookup(mobile, template, **tokens)


class SmsIrSMS(BaseSMS):
    url = "https://api.sms.ir/v1/send/verify"

    def _verify(self, mobile, template_id, params: dict):
        if not valid_template("smsir", template_id):
            raise SMSError("شناسه قالب پیامک معتبر نیست.")
        body = {
            "mobile": mobile,
            "templateId": int(template_id),
            "parameters": [{"name": k, "value": str(v)} for k, v in params.items()],
        }
        try:
            r = requests.post(self.url, json=body, timeout=TIMEOUT,
                              headers={"x-api-key": settings.SMS_API_KEY, "Accept": "application/json"})
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            raise SMSDeliveryUnknown("پاسخ معتبر سرویس پیامک دریافت نشد.") from exc
        if not isinstance(data, dict) or "status" not in data:
            raise SMSDeliveryUnknown("پاسخ معتبر سرویس پیامک دریافت نشد.")
        if not r.ok or data.get("status") != 1:
            raise SMSError(data.get("message", "خطای نامشخص"))

    def send_otp(self, mobile, code):
        self._verify(mobile, settings.SMS_OTP_TEMPLATE, {getattr(settings, "SMS_OTP_PARAM", "CODE"): code})

    def send_template(self, mobile, template, **tokens):
        self._verify(mobile, template, {k.upper(): v for k, v in tokens.items()})

    def send_price_alert(self, mobile, template, price):
        self._verify(mobile, template, {getattr(settings, "SMS_PRICE_ALERT_PARAM", "PRICE"): price})


PROVIDERS = {"disabled": DisabledSMS, "console": ConsoleSMS, "kavenegar": KavenegarSMS, "smsir": SmsIrSMS}


def get_sms() -> BaseSMS:
    return PROVIDERS.get(settings.SMS_PROVIDER, DisabledSMS)()


def notify(mobile: str, **tokens) -> bool:
    """ارسال پیامک اطلاع‌رسانی بدون توقف برنامه در صورت خطا."""
    try:
        get_sms().send_template(mobile, settings.SMS_NOTIFY_TEMPLATE, **tokens)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("SMS notify failed (%s)", type(exc).__name__)
        return False
