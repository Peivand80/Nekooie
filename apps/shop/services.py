from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.core.models import AuditLog, SiteSettings
from apps.pricing.calculator import price_breakdown, weight_for_budget
from apps.pricing.services import PriceUnavailable, shop_gram18_price

from .models import Order, OrderItem, Product
from .price_shares import price_shares


class OrderError(Exception):
    pass


def product_percents(product: Product, s: SiteSettings):
    profit = product.profit_percent if product.profit_percent is not None else s.default_profit_percent
    return product.wage_percent, product.commission_percent, profit


def parse_weight(raw) -> Decimal:
    from apps.core.utils import to_latin_digits

    try:
        return Decimal(to_latin_digits(str(raw)).replace("/", ".").strip())
    except (InvalidOperation, ValueError):
        raise OrderError("وزن نامعتبر است.") from None


def validate_weight(product: Product, weight: Decimal):
    if weight < product.min_weight:
        raise OrderError(f"حداقل وزن سفارش {product.min_weight} گرم است.")
    if weight > product.max_weight:
        raise OrderError(f"حداکثر وزن هر سفارش {product.max_weight} گرم است.")
    if product.weight_step and (weight / product.weight_step) % 1 != 0:
        raise OrderError(f"وزن باید مضربی از {product.weight_step} گرم باشد.")


def quote(product: Product, weight=None, quantity=1, budget=None) -> dict:
    """پیش‌فاکتور لحظه‌ای (بدون ثبت سفارش)."""
    s = SiteSettings.load()
    gram18, source, updated = shop_gram18_price()
    wage, comm, profit = product_percents(product, s)
    if not product.sold_by_weight:
        weight = product.fixed_weight
    elif budget is not None:
        weight = weight_for_budget(budget, gram18, product.ayar, wage, comm, profit, s.vat_percent,
                                   step=product.weight_step or Decimal("0.001"))
    weight = Decimal(weight)
    b = price_breakdown(weight * quantity, gram18, product.ayar, wage, comm, profit, s.vat_percent)
    return {
        "breakdown": b.as_dict(), "shares": price_shares(b), "weight": str(weight), "quantity": quantity,
        "gram18": int(gram18), "source": source, "price_time": updated.isoformat(),
        "lock_seconds": s.price_lock_seconds,
        "percents": {"wage": float(wage), "commission": float(comm), "profit": float(profit),
                     "vat": float(s.vat_percent)},
    }


def _check_daily_limit(user, extra_weight: Decimal, s: SiteSettings):
    since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    used = (OrderItem.objects.filter(order__user=user, order__created_at__gte=since,
                                     order__status__in=["pending", "paid", "ready", "delivered"])
            .aggregate(w=Sum(F("weight") * F("quantity")))["w"] or Decimal(0))
    if used + extra_weight > s.max_daily_grams_per_user:
        remain = max(s.max_daily_grams_per_user - used, Decimal(0))
        raise OrderError(f"سقف خرید روزانه شما {s.max_daily_grams_per_user} گرم است "
                         f"(باقی‌مانده امروز: {remain} گرم).")


def create_order(user, product_id: int, weight=None, quantity: int = 1, note: str = "", ip=None) -> Order:
    s = SiteSettings.load()
    if not s.ordering_enabled:
        raise OrderError(s.ordering_disabled_message or "ثبت سفارش موقتاً غیرفعال است.")
    if not user.is_kyc_verified:
        raise OrderError("برای ثبت سفارش ابتدا احراز هویت را کامل کنید.")
    if Order.objects.filter(user=user, status=Order.Status.PENDING, expires_at__gt=timezone.now()).count() >= 3:
        raise OrderError("شما چند سفارش پرداخت‌نشده دارید. ابتدا آن‌ها را پرداخت یا لغو کنید.")
    quantity = max(1, min(int(quantity or 1), 20))

    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product_id, is_active=True)
        if product.sold_by_weight:
            weight = parse_weight(weight)
            validate_weight(product, weight)
            quantity = 1
            if product.stock_weight < weight:
                raise OrderError(f"موجودی کافی نیست (موجودی فعلی: {product.stock_weight} گرم).")
        else:
            weight = product.fixed_weight
            if product.stock_qty < quantity:
                raise OrderError("موجودی این کالا کافی نیست.")
        total_weight = weight * quantity
        _check_daily_limit(user, total_weight, s)

        try:
            gram18, source, ptime = shop_gram18_price()
        except PriceUnavailable as e:
            raise OrderError(str(e)) from e
        wage, comm, profit = product_percents(product, s)
        b = price_breakdown(total_weight, gram18, product.ayar, wage, comm, profit, s.vat_percent)

        order = Order.objects.create(
            user=user, gram18_price=int(gram18), price_source=source, price_time=ptime,
            vat_percent=s.vat_percent, gold_value=b.gold_value, wage=b.wage, commission=b.commission,
            profit=b.profit, vat=b.vat, total=b.total, customer_note=note[:300], ip=ip,
            expires_at=timezone.now() + timedelta(seconds=s.price_lock_seconds),
        )
        OrderItem.objects.create(
            order=order, product=product, title=product.title, ayar=product.ayar, weight=weight,
            assay_passport=product.assay_passport, quantity=quantity, gram_price=b.gram_price, wage_percent=wage, commission_percent=comm,
            profit_percent=profit, gold_value=b.gold_value, wage=b.wage, commission=b.commission,
            profit=b.profit, vat=b.vat, total=b.total,
        )
        # رزرو موجودی
        if product.sold_by_weight:
            product.stock_weight = F("stock_weight") - weight
        else:
            product.stock_qty = F("stock_qty") - quantity
        product.save(update_fields=["stock_weight", "stock_qty"])
    AuditLog.log("order_created", user=user, order=order.code, total=order.total)
    return order


def release_stock(order: Order):
    for item in order.items.select_related("product"):
        p = item.product
        if p.sold_by_weight:
            Product.objects.filter(pk=p.pk).update(stock_weight=F("stock_weight") + item.weight * item.quantity)
        else:
            Product.objects.filter(pk=p.pk).update(stock_qty=F("stock_qty") + item.quantity)


def cancel_order(order: Order, by_user=None, reason="cancelled"):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != Order.Status.PENDING:
            raise OrderError("فقط سفارش‌های پرداخت‌نشده قابل لغو هستند.")
        order.status = Order.Status.CANCELLED if reason == "cancelled" else Order.Status.EXPIRED
        order.save(update_fields=["status", "updated_at"])
        release_stock(order)
        if hasattr(order, "appointment"):
            order.appointment.cancel()
    AuditLog.log(f"order_{reason}", user=by_user, order=order.code)
    return order
