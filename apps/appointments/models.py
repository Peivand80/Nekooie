import secrets

from django.db import models

from apps.core.models import Branch, TimeStamped

WEEKDAYS = [(0, "شنبه"), (1, "یکشنبه"), (2, "دوشنبه"), (3, "سه‌شنبه"), (4, "چهارشنبه"), (5, "پنجشنبه"),
            (6, "جمعه")]


def iran_weekday(d):
    """شنبه=۰ ... جمعه=۶"""
    return (d.weekday() + 2) % 7


class WorkingHours(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="hours", verbose_name="شعبه")
    weekday = models.PositiveSmallIntegerField("روز هفته", choices=WEEKDAYS)
    open_time = models.TimeField("شروع")
    close_time = models.TimeField("پایان")
    slot_minutes = models.PositiveSmallIntegerField("طول هر نوبت (دقیقه)", default=20)
    capacity_per_slot = models.PositiveSmallIntegerField("ظرفیت هر نوبت (نفر)", default=3,
                                                         help_text="تعداد باجه/کارمند تحویل همزمان")

    class Meta:
        verbose_name = "ساعت کاری"
        verbose_name_plural = "ساعات کاری"
        ordering = ["branch", "weekday", "open_time"]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.open_time:%H:%M}-{self.close_time:%H:%M}"


class Holiday(models.Model):
    date = models.DateField("تاریخ (میلادی)")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.CASCADE,
                               verbose_name="شعبه (خالی = همه)")
    title = models.CharField("مناسبت", max_length=100, blank=True)

    class Meta:
        verbose_name = "تعطیلی"
        verbose_name_plural = "تعطیلات"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.title}"


def _pickup_code():
    return "".join(secrets.choice("0123456789") for _ in range(6))


class Appointment(TimeStamped):
    class Status(models.TextChoices):
        BOOKED = "booked", "رزرو شده"
        CHECKED_IN = "checked_in", "حاضر در شعبه"
        DONE = "done", "تحویل انجام شد"
        NO_SHOW = "no_show", "عدم مراجعه"
        CANCELLED = "cancelled", "لغو شده"

    order = models.OneToOneField("shop.Order", on_delete=models.CASCADE, related_name="appointment",
                                 verbose_name="سفارش")
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, verbose_name="شعبه")
    start = models.DateTimeField("شروع نوبت", db_index=True)
    end = models.DateTimeField("پایان نوبت")
    status = models.CharField("وضعیت", max_length=12, choices=Status.choices, default=Status.BOOKED)
    pickup_code = models.CharField("کد تحویل", max_length=6, default=_pickup_code)
    reminded = models.BooleanField(default=False)

    class Meta:
        verbose_name = "نوبت تحویل"
        verbose_name_plural = "نوبت‌های تحویل"
        ordering = ["start"]
        indexes = [models.Index(fields=["branch", "start"])]

    def __str__(self):
        return f"{self.order.code} @ {self.start:%Y-%m-%d %H:%M}"

    def cancel(self):
        self.status = self.Status.CANCELLED
        self.save(update_fields=["status", "updated_at"])

    ACTIVE = ("booked", "checked_in", "done")
