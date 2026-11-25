from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.core.utils import get_client_ip, rate_limited, to_latin_digits
from apps.pricing.services import PriceUnavailable

from .models import Order, Product
from .services import OrderError, cancel_order, create_order, parse_weight, quote, validate_weight


def product_list(request):
    kind = request.GET.get("kind")
    qs = Product.objects.filter(is_active=True)
    if kind in Product.Kind.values:
        qs = qs.filter(kind=kind)
    return render(request, "shop/product_list.html", {
        "products": qs, "kinds": Product.Kind.choices, "current_kind": kind})


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    return render(request, "shop/product_detail.html", {"product": product})


@require_GET
def api_quote(request):
    """پیش‌فاکتور لحظه‌ای: ?product=ID&weight=2.5  یا  ?product=ID&budget=50000000 (ریال)"""
    if rate_limited(f"quote:{get_client_ip(request)}", 120, 60):
        return JsonResponse({"error": "درخواست‌های زیاد"}, status=429)
    product = get_object_or_404(Product, pk=request.GET.get("product"), is_active=True)
    try:
        qty = int(request.GET.get("qty", 1))
        budget = request.GET.get("budget")
        if budget:
            budget = Decimal(to_latin_digits(budget).replace(",", ""))
            data = quote(product, budget=budget)
            if Decimal(data["weight"]) < product.min_weight:
                return JsonResponse({"error": f"این مبلغ برای حداقل وزن ({product.min_weight} گرم) کافی نیست."},
                                    status=400)
            if product.sold_by_weight:
                validate_weight(product, Decimal(data["weight"]))
        else:
            weight = parse_weight(request.GET.get("weight", product.min_weight)) if product.sold_by_weight else None
            if weight is not None:
                validate_weight(product, weight)
            data = quote(product, weight=weight, quantity=max(1, min(qty, 20)))
    except (OrderError, PriceUnavailable) as e:
        return JsonResponse({"error": str(e)}, status=400)
    except (ValueError, ArithmeticError):
        return JsonResponse({"error": "ورودی نامعتبر است."}, status=400)
    data["in_stock"] = (product.stock_weight >= Decimal(data["weight"]) if product.sold_by_weight
                        else product.stock_qty >= data["quantity"])
    return JsonResponse(data)


@login_required
@require_POST
def order_create(request):
    if rate_limited(f"order:{request.user.pk}", 10, 600):
        messages.error(request, "تعداد درخواست‌ها زیاد است؛ چند دقیقه صبر کنید.")
        return redirect(request.META.get("HTTP_REFERER") or "shop:products")
    if not request.user.is_kyc_verified:
        messages.warning(request, "برای خرید طلا، تکمیل احراز هویت الزامی است.")
        return redirect("accounts:complete_profile")
    try:
        order = create_order(request.user, int(request.POST.get("product", 0)), request.POST.get("weight"),
                             int(request.POST.get("qty") or 1), request.POST.get("note", ""),
                             ip=get_client_ip(request))
    except (OrderError, ValueError, Product.DoesNotExist) as e:
        messages.error(request, str(e) if isinstance(e, OrderError) else "درخواست نامعتبر است.")
        return redirect(request.META.get("HTTP_REFERER") or "shop:products")
    return redirect("appointments:choose", code=order.code)


@login_required
def my_orders(request):
    qs = Order.objects.filter(user=request.user).prefetch_related("items")
    page = Paginator(qs, 10).get_page(request.GET.get("page"))
    return render(request, "shop/my_orders.html", {"page": page})


@login_required
def order_detail(request, code):
    order = get_object_or_404(Order.objects.prefetch_related("items"), code=code, user=request.user)
    return render(request, "shop/order_detail.html", {"order": order})


@login_required
@require_POST
def order_cancel(request, code):
    order = get_object_or_404(Order, code=code, user=request.user)
    try:
        cancel_order(order, by_user=request.user)
        messages.info(request, "سفارش لغو شد.")
    except OrderError as e:
        messages.error(request, str(e))
    return redirect(order.get_absolute_url())
