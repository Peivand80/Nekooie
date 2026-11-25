from django.db import models

from apps.core.models import TimeStamped


class Payment(TimeStamped):
    class Status(models.TextChoices):
        INITIATED = "initiated", "در انتظار پرداخت"
        SUCCESS = "success", "موفق"
        FAILED = "failed", "ناموفق"
        CANCELLED = "cancelled", "انصراف کاربر"
        NEEDS_REFUND = "refund", "نیازمند بازگشت وجه"

    order = models.ForeignKey("shop.Order", on_delete=models.PROTECT, related_name="payments", verbose_name="سفارش")
    gateway = models.CharField("درگاه", max_length=20)
    amount = models.BigIntegerField("مبلغ (ریال)")
    authority = models.CharField("شناسه تراکنش درگاه", max_length=100, blank=True, db_index=True)
    ref_id = models.CharField("کد رهگیری بانکی", max_length=100, blank=True)
    card_pan = models.CharField("کارت (ماسک)", max_length=25, blank=True)
    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.INITIATED,
                              db_index=True)
    verified_at = models.DateTimeField("زمان تایید", null=True, blank=True)
    raw = models.JSONField("پاسخ خام درگاه", default=dict, blank=True)

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["gateway", "authority"], condition=~models.Q(authority=""),
                                    name="uniq_gateway_authority"),
        ]

    def __str__(self):
        return f"{self.order.code} / {self.amount}"
