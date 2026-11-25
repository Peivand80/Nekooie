"""
احراز هویت مشتری (KYC).
طبق دستورالعمل خرید و فروش برخط طلا، هویت‌سنجی کامل خریدار الزامی است.
روش پیشنهادی: استعلام «شاهکار» (تطبیق مالکیت سیم‌کارت با کد ملی) از طریق یکی از
سرویس‌دهندگان مجاز (مثل زیبال، فینوتک، جیبیت، ...).
پیاده‌سازی زیبال در اینجا آمده؛ پیش از استفاده، آدرس و قالب پاسخ را با مستندات به‌روز سرویس‌دهنده تطبیق دهید.
"""
import logging
from dataclasses import dataclass

import requests
from django.conf import settings

from apps.core.utils import is_valid_national_code

logger = logging.getLogger("nekooie")


@dataclass
class KYCResult:
    ok: bool
    pending: bool = False
    message: str = ""


class LocalKYC:
    """فقط بررسی ساختاری کد ملی؛ تایید نهایی را کارمند در پنل ادمین انجام می‌دهد."""

    def verify(self, user) -> KYCResult:
        if not is_valid_national_code(user.national_code):
            return KYCResult(False, message="کد ملی نامعتبر است.")
        return KYCResult(False, pending=True, message="اطلاعات شما ثبت شد و پس از بررسی کارشناس تایید می‌شود.")


class ZibalShahkarKYC:
    url = "https://api.zibal.ir/v1/facility/shahkarInquiry"

    def verify(self, user) -> KYCResult:
        if not is_valid_national_code(user.national_code):
            return KYCResult(False, message="کد ملی نامعتبر است.")
        try:
            r = requests.post(self.url, timeout=15,
                              headers={"Authorization": f"Bearer {settings.KYC_API_KEY}"},
                              json={"mobile": user.mobile, "nationalCode": user.national_code})
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("KYC provider error: %s", exc)
            return KYCResult(False, pending=True, message="سامانه استعلام در دسترس نیست؛ بررسی دستی انجام می‌شود.")
        if data.get("result") == 1 and data.get("data", {}).get("matched"):
            return KYCResult(True, message="هویت شما با موفقیت تایید شد.")
        return KYCResult(False, message="شماره موبایل به نام این کد ملی ثبت نشده است. "
                                        "لطفاً با سیم‌کارت به نام خودتان ثبت‌نام کنید.")


PROVIDERS = {"local": LocalKYC, "zibal": ZibalShahkarKYC}


def get_kyc():
    return PROVIDERS[settings.KYC_PROVIDER]()
