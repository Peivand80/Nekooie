from datetime import timedelta

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_GET

from apps.core.models import SiteSettings

from .history import backtest_result, closing_points, history_source, parse_backtest
from .models import PriceItem, ShopRate
from .services import PriceUnavailable, current_prices, shop_gram18_price


def prices_page(request):
    items = PriceItem.objects.filter(is_active=True).order_by("sort")
    groups = {}
    for i in items:
        if i.last_source == 'demo' and not settings.DEBUG:
            i.last_price = i.prev_close = i.last_updated = None
        groups.setdefault(i.get_category_display(), []).append(i)
    selected = request.GET.get("symbol", "gold18")
    initial = next((item for item in items if item.symbol == selected), None)
    return render(request, "pricing/prices.html", {
        "groups": groups, "items": items, "initial_symbol": initial.symbol if initial else "gold18",
    })


def calculator_page(request):
    context = {
        "period": request.GET.get("period", "3"), "amount": request.GET.get("amount", "۱۰۰۰۰۰۰۰"),
        "custom_day": request.GET.get("start", ""),
    }
    if "amount" in request.GET:
        try:
            amount, day = parse_backtest(request.GET, timezone.localdate())
            context["backtest"] = backtest_result(amount, day)
        except ValueError as exc:
            context["backtest_error"] = str(exc)
    return render(request, "pricing/calculator.html", context)


@require_GET
def api_current(request):
    """قیمت‌های لحظه‌ای + نرخ فروشگاه (برای نوار قیمت، ماشین‌حساب و صفحه سفارش)."""
    s = SiteSettings.load()
    shop = None
    try:
        price, source, updated = shop_gram18_price()
        shop = {"gram18": int(price), "source": source, "updated": updated.isoformat()}
    except PriceUnavailable as e:
        shop = {"error": str(e)}
    return JsonResponse({
        "items": current_prices(),
        "shop": shop,
        "vat": float(s.vat_percent),
        "profit": float(s.default_profit_percent),
        "server_time": timezone.now().isoformat(),
    })


@require_GET
@cache_page(60)
def api_history(request, symbol):
    item = get_object_or_404(PriceItem, symbol=symbol, is_active=True)
    try:
        days = min(max(int(request.GET.get("days", 7)), 1), 365)
    except ValueError:
        days = 7
    since = timezone.now() - timedelta(days=days)
    quotes, demo = history_source(item)
    qs = quotes.filter(created_at__range=(since, timezone.now()))
    if days > 2:
        rows = closing_points(qs, "day" if days > 60 else "hour")
    else:
        rows = qs.order_by("created_at", "pk").values_list("created_at", "price")
    points = [{"t": t.isoformat(), "p": float(p)} for t, p in rows]
    return JsonResponse({"symbol": symbol, "title": item.title, "points": points, "demo": demo})


@require_GET
def api_shop_rates(request):
    data = []
    for r in ShopRate.objects.select_related("base_item"):
        try:
            p, _, upd = shop_gram18_price(r)
            data.append({"title": r.title, "price": int(p), "updated": upd.isoformat()})
        except PriceUnavailable:
            continue
    return JsonResponse({"rates": data})
