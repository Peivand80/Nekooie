import logging
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.core.models import AuditLog, SiteSettings
from apps.core.utils import to_latin_digits

from .models import PriceFeed, PriceItem, PriceSnapshot, ShopRate

logger = logging.getLogger("nekooie")
CACHE_KEY = "prices:current"


class PriceUnavailable(Exception):
    pass


# ------------------------------------------------------------------ JSON path
_FILTER = re.compile(r"^(?P<key>[^\[]+)\[(?P<f>[^=\]]+)=(?P<v>[^\]]+)\]$")


def json_path(data, path: str):
    """
    خواندن مقدار از JSON با مسیر نقطه‌ای: "a.b.0.c"  یا  "list[symbol=X].price"
    """
    cur = data
    for part in path.split("."):
        m = _FILTER.match(part)
        if m:
            cur = cur[m["key"]]
            cur = next(x for x in cur if str(x.get(m["f"])) == m["v"])
        elif isinstance(cur, list):
            cur = cur[int(part)]
        else:
            cur = cur[part]
    return cur


def parse_number(v) -> Decimal:
    s = to_latin_digits(str(v)).replace(",", "").replace("٬", "").strip()
    return Decimal(s)


# ------------------------------------------------------------------ fetch & store
def record_price(item: PriceItem, price: Decimal, source: str, user=None, force=False) -> bool:
    """ثبت قیمت با بررسی جهش غیرعادی. خروجی True یعنی ثبت شد."""
    if price <= 0:
        return False
    if item.last_price and not force:
        jump = abs(price - item.last_price) / item.last_price * 100
        if jump > item.max_jump_percent:
            logger.warning("Price jump rejected for %s: %s -> %s (%.2f%%)", item.symbol, item.last_price,
                           price, jump)
            AuditLog.log("price_jump_rejected", symbol=item.symbol, old=str(item.last_price),
                         new=str(price), source=source)
            return False
    now = timezone.now()
    with transaction.atomic():
        # قیمت پایانی روز قبل برای محاسبه درصد تغییر
        today = timezone.localtime(now).date()
        if item.last_updated and timezone.localtime(item.last_updated).date() < today:
            item.prev_close = item.last_price
        item.last_price, item.last_source, item.last_updated = price, source, now
        item.save(update_fields=["last_price", "prev_close", "last_source", "last_updated"])
        PriceSnapshot.objects.create(item=item, price=price, source=source, created_by=user)
    cache.delete(CACHE_KEY)
    return True


def fetch_feed(feed: PriceFeed) -> int:
    headers = {"Accept": "application/json", "User-Agent": "NekooieGold/1.0"}
    if feed.auth_header and feed.auth_value:
        headers[feed.auth_header] = feed.auth_value
    resp = requests.get(feed.url, headers=headers, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    items = {i.symbol: i for i in PriceItem.objects.filter(is_active=True, symbol__in=feed.mapping.keys())}
    saved = 0
    for symbol, path in feed.mapping.items():
        item = items.get(symbol)
        if not item:
            continue
        try:
            value = parse_number(json_path(data, path))
        except (KeyError, IndexError, StopIteration, TypeError, InvalidOperation, ValueError) as exc:
            logger.warning("Feed %s: cannot read %s at %s (%s)", feed.name, symbol, path, exc)
            continue
        mult = feed.multiplier if item.unit == PriceItem.Unit.RIAL else Decimal(1)
        if record_price(item, (value * mult).quantize(Decimal("1")), feed.name):
            saved += 1
    return saved


def fetch_all_feeds() -> dict:
    result = {}
    for feed in PriceFeed.objects.filter(is_active=True):
        try:
            result[feed.name] = fetch_feed(feed)
            feed.last_ok_at, feed.last_error = timezone.now(), ""
        except Exception as exc:  # noqa: BLE001
            result[feed.name] = f"error: {exc}"
            feed.last_error = str(exc)[:1000]
            logger.warning("Feed %s failed: %s", feed.name, exc)
        feed.save(update_fields=["last_ok_at", "last_error"])
    return result


# ------------------------------------------------------------------ read
def current_prices() -> list[dict]:
    data = cache.get(CACHE_KEY)
    if data is None:
        items = PriceItem.objects.filter(is_active=True, last_price__isnull=False)
        if not (settings.DEBUG or getattr(settings, "ALLOW_DEMO_PRICES", False)):
            items = items.exclude(last_source="demo")
        data = [
            {
                "symbol": i.symbol, "title": i.title, "category": i.category, "unit": i.unit,
                "price": int(i.last_price) if i.unit == "rial" else float(i.last_price),
                "change": i.change_percent, "ticker": i.show_in_ticker,
                "updated": i.last_updated.isoformat() if i.last_updated else None,
            }
            for i in items
        ]
        cache.set(CACHE_KEY, data, 15)
    return data


def shop_gram18_price(rate: ShopRate | None = None) -> tuple[Decimal, str, timezone.datetime]:
    """
    نرخ معاملاتی فروشگاه برای هر گرم ۱۸ عیار.
    اگر قیمت قدیمی باشد PriceUnavailable می‌دهد تا سفارش با قیمت نامعتبر ثبت نشود.
    """
    rate = rate or ShopRate.objects.select_related("base_item").first()
    if rate is None:
        raise PriceUnavailable("نرخ فروشگاه تعریف نشده است.")
    s = SiteSettings.load()
    max_age = timedelta(minutes=s.price_stale_minutes)
    if rate.use_manual and rate.manual_price:
        if rate.manual_set_at and timezone.now() - rate.manual_set_at > max_age * 8:
            raise PriceUnavailable("نرخ دستی منقضی شده است؛ مدیر باید نرخ را به‌روز کند.")
        return Decimal(rate.manual_price), "manual", rate.manual_set_at or timezone.now()
    item = rate.base_item
    if item.last_source == "demo" and not (settings.DEBUG or getattr(settings, "ALLOW_DEMO_PRICES", False)):
        raise PriceUnavailable("نرخ معاملاتی هنوز ثبت نشده است.")
    if not item.last_price or not item.last_updated or timezone.now() - item.last_updated > max_age:
        raise PriceUnavailable("قیمت لحظه‌ای در دسترس نیست. چند دقیقه دیگر تلاش کنید.")
    price = item.last_price * (1 + rate.sell_markup_percent / 100)
    return price.quantize(Decimal("1")), item.last_source, item.last_updated
