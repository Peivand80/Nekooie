"""
درگاه‌های پرداخت شاپرکی. همه مبالغ به «ریال».
- زرین‌پال  : https://www.zarinpal.com/docs/paymentGateway/
- زیبال     : https://help.zibal.ir/IPG/API/
مهم: تایید (verify) همیشه سمت سرور و با مبلغ ذخیره‌شده در دیتابیس انجام می‌شود، نه با داده برگشتی از مرورگر.
"""
import logging
from dataclasses import dataclass, field

import requests
from django.conf import settings
from django.urls import reverse

logger = logging.getLogger("nekooie")
TIMEOUT = 15


class GatewayError(Exception):
    pass


@dataclass
class VerifyResult:
    ok: bool
    ref_id: str = ""
    card_pan: str = ""
    already_verified: bool = False
    raw: dict = field(default_factory=dict)
    message: str = ""


class BaseGateway:
    name = "base"

    def request(self, payment, callback_url: str, mobile: str, description: str) -> str:
        """ثبت تراکنش و بازگرداندن آدرس هدایت کاربر به درگاه."""
        raise NotImplementedError

    def authority_from_callback(self, params) -> str:
        raise NotImplementedError

    def callback_is_success(self, params) -> bool:
        raise NotImplementedError

    def verify(self, payment) -> VerifyResult:
        raise NotImplementedError


class ZarinpalGateway(BaseGateway):
    name = "zarinpal"

    @property
    def base(self):
        return "https://sandbox.zarinpal.com" if settings.PAYMENT_SANDBOX else "https://payment.zarinpal.com"

    def request(self, payment, callback_url, mobile, description):
        body = {"merchant_id": settings.PAYMENT_MERCHANT_ID, "amount": payment.amount, "currency": "IRR",
                "callback_url": callback_url, "description": description[:250],
                "metadata": {"mobile": mobile, "order_id": payment.order.code}}
        try:
            r = requests.post(f"{self.base}/pg/v4/payment/request.json", json=body, timeout=TIMEOUT)
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            raise GatewayError("اتصال به درگاه برقرار نشد.") from exc
        d = data.get("data") or {}
        if d.get("code") != 100:
            logger.warning("Zarinpal request error: %s", data.get("errors"))
            raise GatewayError("درگاه پرداخت درخواست را نپذیرفت.")
        payment.authority = d["authority"]
        payment.raw = {"request": data}
        payment.save(update_fields=["authority", "raw"])
        return f"{self.base}/pg/StartPay/{d['authority']}"

    def authority_from_callback(self, params):
        return params.get("Authority", "")

    def callback_is_success(self, params):
        return params.get("Status") == "OK"

    def verify(self, payment):
        body = {"merchant_id": settings.PAYMENT_MERCHANT_ID, "amount": payment.amount,
                "authority": payment.authority}
        try:
            r = requests.post(f"{self.base}/pg/v4/payment/verify.json", json=body, timeout=TIMEOUT)
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            raise GatewayError("تایید تراکنش انجام نشد.") from exc
        d = data.get("data") or {}
        code = d.get("code")
        if code in (100, 101):
            return VerifyResult(True, str(d.get("ref_id", "")), d.get("card_pan", ""), code == 101, data)
        return VerifyResult(False, raw=data, message="پرداخت توسط بانک تایید نشد.")


class ZibalGateway(BaseGateway):
    name = "zibal"
    base = "https://gateway.zibal.ir"

    @property
    def merchant(self):
        return "zibal" if settings.PAYMENT_SANDBOX else settings.PAYMENT_MERCHANT_ID

    def request(self, payment, callback_url, mobile, description):
        body = {"merchant": self.merchant, "amount": payment.amount, "callbackUrl": callback_url,
                "description": description[:250], "orderId": f"{payment.order.code}-{payment.pk}",
                "mobile": mobile}
        try:
            data = requests.post(f"{self.base}/v1/request", json=body, timeout=TIMEOUT).json()
        except (requests.RequestException, ValueError) as exc:
            raise GatewayError("اتصال به درگاه برقرار نشد.") from exc
        if data.get("result") != 100:
            raise GatewayError("درگاه پرداخت درخواست را نپذیرفت.")
        payment.authority = str(data["trackId"])
        payment.raw = {"request": data}
        payment.save(update_fields=["authority", "raw"])
        return f"{self.base}/start/{data['trackId']}"

    def authority_from_callback(self, params):
        return params.get("trackId", "")

    def callback_is_success(self, params):
        return params.get("success") == "1"

    def verify(self, payment):
        try:
            data = requests.post(f"{self.base}/v1/verify", timeout=TIMEOUT,
                                 json={"merchant": self.merchant, "trackId": int(payment.authority)}).json()
        except (requests.RequestException, ValueError) as exc:
            raise GatewayError("تایید تراکنش انجام نشد.") from exc
        result = data.get("result")
        if result in (100, 201) and int(data.get("amount", 0)) == payment.amount:
            return VerifyResult(True, str(data.get("refNumber", "")), data.get("cardNumber", ""), result == 201, data)
        return VerifyResult(False, raw=data, message="پرداخت توسط بانک تایید نشد.")


class DummyGateway(BaseGateway):
    """فقط برای توسعه و تست: یک صفحه شبیه‌ساز درگاه."""

    name = "dummy"

    def request(self, payment, callback_url, mobile, description):
        import secrets

        payment.authority = "DUMMY-" + secrets.token_hex(8)
        payment.save(update_fields=["authority"])
        return reverse("payments:dummy", args=[payment.authority])

    def authority_from_callback(self, params):
        return params.get("Authority", "")

    def callback_is_success(self, params):
        return params.get("Status") == "OK"

    def verify(self, payment):
        return VerifyResult(True, ref_id="TEST" + payment.authority[-6:], card_pan="6037-99**-****-1234",
                            raw={"dummy": True})


GATEWAYS = {"zarinpal": ZarinpalGateway, "zibal": ZibalGateway, "dummy": DummyGateway}


def get_gateway(name: str | None = None) -> BaseGateway:
    name = name or settings.PAYMENT_GATEWAY
    if name == "dummy" and not (settings.DEBUG or settings.SETTINGS_MODULE.endswith(".test")):
        raise GatewayError("درگاه آزمایشی در محیط تولید غیرفعال است.")
    return GATEWAYS[name]()
