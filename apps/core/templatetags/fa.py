"""فیلترهای قالب: اعداد فارسی، تومان، تاریخ شمسی."""
from decimal import Decimal, InvalidOperation

import jdatetime
from django import template
from django.utils import timezone

from apps.core.utils import format_number, number_to_words, to_fa_digits

register = template.Library()

FA_MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
             "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
FA_WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]


@register.filter
def fa(value):
    return to_fa_digits(value)


@register.filter
def num(value):
    try:
        return format_number(value)
    except (TypeError, ValueError):
        return value


@register.filter
def toman(rial):
    """نمایش مبلغ ریالی به تومان با جداکننده فارسی."""
    try:
        return format_number(int(Decimal(rial) / 10))
    except (TypeError, ValueError, InvalidOperation):
        return "—"


@register.filter
def toman_words(rial):
    try:
        return number_to_words(int(Decimal(rial) / 10)) + " تومان"
    except (TypeError, ValueError, InvalidOperation):
        return ""


@register.filter
def grams(value):
    try:
        v = Decimal(value).normalize()
        return to_fa_digits(f"{v:f}")
    except (TypeError, InvalidOperation):
        return value


@register.filter
def jdate(value, fmt="full"):
    """تاریخ شمسی: full = «۵ آذر ۱۴۰۵ — ۱۴:۳۰»، date = «۱۴۰۵/۰۹/۰۵»"""
    if not value:
        return ""
    if hasattr(value, "tzinfo") and value.tzinfo is not None:
        value = timezone.localtime(value)
    jd = jdatetime.datetime.fromgregorian(datetime=value) if hasattr(value, "hour") \
        else jdatetime.date.fromgregorian(date=value)
    if fmt == "date":
        return to_fa_digits(f"{jd.year}/{jd.month:02d}/{jd.day:02d}")
    if fmt == "day":
        return to_fa_digits(f"{FA_WEEKDAYS[jd.weekday()]} {jd.day} {FA_MONTHS[jd.month - 1]}")
    if fmt == "time" and hasattr(jd, "hour"):
        return to_fa_digits(f"{jd.hour:02d}:{jd.minute:02d}")
    s = f"{jd.day} {FA_MONTHS[jd.month - 1]} {jd.year}"
    if hasattr(jd, "hour"):
        s += f" — {jd.hour:02d}:{jd.minute:02d}"
    return to_fa_digits(s)
