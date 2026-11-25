import secrets

from django.db import models
from django.urls import reverse

from apps.core.fields import EncryptedCharField


class InvoiceCounter(models.Model):
    """شماره‌گذاری پیوسته فاکتور به تفکیک سال شمسی (بدون شکاف، با قفل ردیف)."""

    year = models.PositiveSmallIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)


def _verify_token():
    return secrets.token_urlsafe(16)


class Invoice(models.Model):
    order = models.OneToOneField("shop.Order", on_delete=models.PROTECT, related_name="invoice",
                                 verbose_name="سفارش")
    payment = models.ForeignKey("payments.Payment", on_delete=models.PROTECT, null=True, verbose_name="پرداخت")
    number = models.CharField("شماره فاکتور", max_length=20, unique=True)
    issued_at = models.DateTimeField("تاریخ صدور", auto_now_add=True)

    # تصویر اطلاعات در لحظه صدور (تغییرات بعدی روی فاکتور اثر ندارد)
    seller = models.JSONField("اطلاعات فروشنده")
    buyer_name = models.CharField("نام خریدار", max_length=150)
    buyer_mobile = models.CharField("موبایل خریدار", max_length=11)
    buyer_national_code = EncryptedCharField("کد ملی خریدار")
    lines = models.JSONField("اقلام")

    gold_value = models.BigIntegerField("ارزش طلا")
    wage = models.BigIntegerField("اجرت")
    commission = models.BigIntegerField("حق‌العمل")
    profit = models.BigIntegerField("سود فروشنده")
    vat = models.BigIntegerField("مالیات بر ارزش افزوده")
    total = models.BigIntegerField("جمع کل (ریال)")
    vat_percent = models.DecimalField(max_digits=5, decimal_places=2)

    verify_token = models.CharField(max_length=32, unique=True, default=_verify_token, editable=False)
    tax_tracking_id = models.CharField("شماره منحصربه‌فرد مالیاتی (سامانه مودیان)", max_length=40, blank=True,
                                       help_text="پس از ارسال به سامانه مودیان/جامع تجارت وارد شود.")
    tax_submitted_at = models.DateTimeField("زمان ارسال به سامانه مودیان", null=True, blank=True)

    class Meta:
        verbose_name = "فاکتور"
        verbose_name_plural = "فاکتورها"
        ordering = ["-issued_at"]

    def __str__(self):
        return self.number

    def get_absolute_url(self):
        return reverse("invoices:detail", args=[self.number])

    def get_verify_url(self):
        return reverse("invoices:verify", args=[self.verify_token])
