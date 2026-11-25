"""Historical prices use Tehran trading dates and the last saved quote per bucket."""
import re
from datetime import datetime, time, timedelta
from decimal import Decimal, localcontext

import jdatetime
from django.conf import settings
from django.core.cache import cache
from django.db.models import F, Window
from django.db.models.functions import RowNumber, TruncDate, TruncHour
from django.utils import timezone

from apps.core.utils import round_rial, to_latin_digits

from .models import PriceItem


MARKETS = (
    ("gold18", "هر گرم طلای ۱۸ عیار"),
    ("mesghal", "مظنهٔ مثقال طلا"),
    ("coin_emami", "سکهٔ امامی"),
)


def history_source(item):
    valid = item.snapshots.filter(price__gt=0)
    real = valid.exclude(source="demo")
    if settings.DEBUG and not real.exists():
        return valid.filter(source="demo"), True
    return real, False


def closing_points(quotes, by="day"):
    bucket = TruncDate("created_at") if by == "day" else TruncHour("created_at")
    rows = quotes.annotate(
        position=Window(
            expression=RowNumber(), partition_by=bucket,
            order_by=[F("created_at").desc(), F("pk").desc()],
        )
    ).filter(position=1).order_by("created_at")
    return list(rows.values_list("created_at", "price"))


def line_shape(points):
    """SVG geometry with time-proportional x and a padded range on y."""
    if len(points) < 2:
        return None
    start, end = points[0][0], points[-1][0]
    elapsed = (end - start).total_seconds()
    if elapsed <= 0:
        return None
    values = [value for _, value in points]
    low, high = min(values), max(values)
    coords = []
    for moment, value in points:
        x = 3 + 394 * (moment - start).total_seconds() / elapsed
        y = 50 if high == low else 86 - float((value - low) / (high - low)) * 72
        coords.append(f"{x:.2f},{y:.2f}")
    return {"line": " ".join(coords), "area": "3,99 " + " ".join(coords) + " 397,99"}


def homepage_series():
    key = f"markets:homepage:v1:{int(settings.DEBUG)}"
    rows = cache.get(key)
    if rows is not None:
        return rows
    now = timezone.now()
    active = PriceItem.objects.filter(is_active=True, unit=PriceItem.Unit.RIAL).in_bulk(
        [s for s, _ in MARKETS], field_name="symbol",
    )
    rows = []
    for symbol, title in MARKETS:
        item = active.get(symbol)
        data = {"symbol": symbol, "title": title}
        if item:
            quotes, demo = history_source(item)
            points = closing_points(quotes.filter(created_at__range=(now - timedelta(days=7), now)), "hour")
            if points:
                last_date, last_price = points[-1]
                data.update(price=last_price, start=points[0][0], end=last_date, shape=line_shape(points), demo=demo)
                if data["shape"]:
                    data["change"] = ((last_price / points[0][1] - 1) * 100).quantize(Decimal(".01"))
        rows.append(data)
    cache.set(key, rows, 60)
    return rows


def months_before(day, months):
    """Clamp to the end of the target Persian calendar month."""
    local = jdatetime.date.fromgregorian(date=day)
    year, month0 = divmod(local.year * 12 + local.month - 1 - months, 12)
    month = month0 + 1
    max_day = 31 if month <= 6 else 30
    if month == 12 and not jdatetime.date(year, 1, 1).isleap():
        max_day = 29
    return jdatetime.date(year, month, min(local.day, max_day)).togregorian()


def parse_backtest(params, today):
    amount = to_latin_digits(params.get("amount", "")).strip().replace(",", "").replace("٬", "")
    if not re.fullmatch(r"[0-9]{1,15}", amount) or int(amount) <= 0:
        raise ValueError("مبلغ را به تومان و به‌صورت عدد صحیح مثبت، حداکثر ۱۵ رقم، وارد کنید.")
    period = params.get("period", "3")
    if period == "custom":
        raw = to_latin_digits(params.get("start", "")).strip()
        match = re.fullmatch(r"([0-9]{4})[/\-]([0-9]{1,2})[/\-]([0-9]{1,2})", raw)
        try:
            day = jdatetime.date(*map(int, match.groups())).togregorian() if match else None
        except (ValueError, OverflowError):
            day = None
        if day is None:
            raise ValueError("تاریخ شمسی معتبر را با قالب سال/ماه/روز وارد کنید.")
    elif period in {"3", "6", "12"}:
        day = months_before(today, int(period))
    else:
        raise ValueError("یکی از بازه‌های زمانی را انتخاب کنید.")
    if not months_before(today, 12) <= day < today:
        raise ValueError("تاریخ خرید باید در یک سال گذشته و پیش از امروز باشد.")
    return Decimal(amount), day


def backtest_result(amount, day):
    item = PriceItem.objects.filter(symbol="gold18", unit=PriceItem.Unit.RIAL, is_active=True).first()
    if item is None:
        raise ValueError("هنوز تاریخچهٔ طلای ۱۸ عیار در دسترس نیست.")
    now = timezone.now()
    today = timezone.localdate(now)
    quotes, demo = history_source(item)
    # All budgets and start dates share the same cached year of daily closes.
    key = f"markets:daily:v1:{item.pk}:{today}:{int(demo)}"
    daily = cache.get(key)
    if daily is None:
        first = timezone.make_aware(datetime.combine(months_before(today, 12), time.min))
        daily = closing_points(quotes.filter(created_at__range=(first, now)))
        cache.set(key, daily, 60)
    points = [(moment, price) for moment, price in daily if timezone.localdate(moment) >= day]
    if not points or timezone.localdate(points[0][0]) != day:
        raise ValueError("برای تاریخ خرید انتخاب‌شده قیمتی ثبت نشده است. تاریخ دیگری را انتخاب کنید.")
    if len(points) < 2:
        raise ValueError("پس از روز خرید، قیمت جدیدی برای مقایسه ثبت نشده است.")
    first_time, first_price = points[0]
    last_time, last_price = points[-1]
    with localcontext() as arithmetic:
        arithmetic.prec = 60
        grams = amount * 10 / first_price
        value = amount * last_price / first_price
        return {
            "weight": grams.quantize(Decimal(".0001")),
            "amount": amount, "value": round_rial(value), "gain": round_rial(value - amount),
            "percent": ((last_price / first_price - 1) * 100).quantize(Decimal(".01")),
            "start": first_time, "end": last_time, "is_today": timezone.localdate(last_time) == today,
            "start_price": first_price, "end_price": last_price, "demo": demo,
            "shape": line_shape(points),
            "high": round_rial(amount * max(p for _, p in points) / first_price),
            "low": round_rial(amount * min(p for _, p in points) / first_price),
        }
