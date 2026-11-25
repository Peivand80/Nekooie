import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.utils import keyed_hash

from .models import OTPCode
from .sms import SMSError, get_sms, otp_available


class OTPError(Exception):
    pass


def _gen_code() -> str:
    return "".join(secrets.choice("0123456789") for _ in range(settings.OTP_LENGTH))


def seconds_until_resend(mobile: str) -> int:
    last = OTPCode.objects.filter(mobile=mobile).order_by("-created_at").first()
    if not last:
        return 0
    wait = settings.OTP_RESEND_SECONDS - (timezone.now() - last.created_at).total_seconds()
    return max(0, int(wait))


def send_otp(mobile: str, ip: str | None = None, purpose: str = "login") -> OTPCode:
    if not otp_available():
        raise OTPError("ورود پیامکی هنوز فعال نشده است.")
    wait = seconds_until_resend(mobile)
    if wait:
        raise OTPError(f"لطفاً {wait} ثانیه دیگر دوباره تلاش کنید.")
    code = _gen_code()
    otp = OTPCode.objects.create(
        mobile=mobile, code_hash=keyed_hash(f"{mobile}:{code}"), purpose=purpose, ip=ip,
        expires_at=timezone.now() + timedelta(seconds=settings.OTP_TTL_SECONDS),
    )
    # کدهای قبلی باطل شوند
    OTPCode.objects.filter(mobile=mobile, is_used=False).exclude(pk=otp.pk).update(is_used=True)
    try:
        get_sms().send_otp(mobile, code)
    except SMSError as exc:
        otp.delete()
        raise OTPError("ارسال پیامک با خطا مواجه شد. چند دقیقه دیگر تلاش کنید.") from exc
    return otp


def verify_otp(mobile: str, code: str, purpose: str = "login") -> bool:
    """True = کد صحیح. در صورت انقضا/تلاش زیاد OTPError. (ثبت تلاش‌ها حتماً commit می‌شود)"""
    if not otp_available():
        raise OTPError("ورود پیامکی هنوز فعال نشده است.")
    error = None
    with transaction.atomic():
        otp = (OTPCode.objects.select_for_update()
               .filter(mobile=mobile, purpose=purpose, is_used=False).order_by("-created_at").first())
        if not otp or otp.is_expired:
            error = "کد منقضی شده است؛ کد جدید دریافت کنید."
        elif otp.attempts >= settings.OTP_MAX_ATTEMPTS:
            otp.is_used = True
            otp.save(update_fields=["is_used"])
            error = "تعداد تلاش‌ها بیش از حد مجاز است؛ کد جدید دریافت کنید."
        else:
            otp.attempts += 1
            ok = hmac.compare_digest(otp.code_hash, keyed_hash(f"{mobile}:{code}"))
            if ok:
                otp.is_used = True
            otp.save(update_fields=["attempts", "is_used"])
    if error:
        raise OTPError(error)
    return ok
