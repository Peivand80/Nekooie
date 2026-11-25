import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.sms import notify
from apps.core.models import AuditLog
from apps.core.utils import rate_limited
from apps.invoices.services import issue_invoice
from apps.shop.models import Order

from .gateways import GatewayError, get_gateway
from .models import Payment

logger = logging.getLogger("nekooie")


@login_required
def review(request, code):
    order = get_object_or_404(Order.objects.prefetch_related("items"), code=code, user=request.user)
    if order.status != Order.Status.PENDING:
        return redirect(order.get_absolute_url())
    if not hasattr(order, "appointment"):
        return redirect("appointments:choose", code=order.code)
    return render(request, "payments/review.html", {"order": order})


@login_required
@require_POST
def start(request, code):
    if rate_limited(f"paystart:{request.user.pk}", 10, 600):
        messages.error(request, "تلاش‌های زیاد؛ کمی بعد دوباره امتحان کنید.")
        return redirect("payments:review", code=code)
    order = get_object_or_404(Order, code=code, user=request.user)
    if not order.is_payable:
        messages.error(request, "مهلت پرداخت این پیش‌فاکتور به پایان رسیده است. لطفاً سفارش جدید ثبت کنید.")
        return redirect(order.get_absolute_url())
    if not request.POST.get("accept"):
        messages.error(request, "برای ادامه، پذیرش شرایط خرید الزامی است.")
        return redirect("payments:review", code=code)
    gw = get_gateway()
    payment = Payment.objects.create(order=order, gateway=gw.name, amount=order.total)
    callback = settings.SITE_URL + reverse("payments:callback", args=[payment.pk])
    try:
        url = gw.request(payment, callback, request.user.mobile, f"خرید طلا - سفارش {order.code}")
    except GatewayError as e:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, str(e))
        return redirect("payments:review", code=code)
    AuditLog.log("payment_started", request, order=order.code, payment=payment.pk, amount=payment.amount)
    return redirect(url)


def callback(request, pk):
    """
    بازگشت از درگاه. توجه: این صفحه ممکن است بدون نشست کاربر فراخوانی شود؛
    بنابراین هویت از روی رکورد پرداخت تشخیص داده می‌شود و تایید سمت سرور انجام می‌گیرد.
    """
    payment = get_object_or_404(Payment.objects.select_related("order__user"), pk=pk)
    gw = get_gateway(payment.gateway)
    params = request.GET
    if gw.authority_from_callback(params) != payment.authority:
        AuditLog.log("payment_authority_mismatch", request, payment=payment.pk)
        raise Http404

    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if payment.status == Payment.Status.SUCCESS:
            return redirect("payments:result", pk=payment.pk)
        if payment.status != Payment.Status.INITIATED:
            return redirect("payments:result", pk=payment.pk)
        if not gw.callback_is_success(params):
            payment.status = Payment.Status.CANCELLED
            payment.save(update_fields=["status", "updated_at"])
            return redirect("payments:result", pk=payment.pk)
        try:
            res = gw.verify(payment)
        except GatewayError as e:
            logger.error("verify error payment=%s: %s", payment.pk, e)
            messages.error(request, "تایید پرداخت با خطا روبه‌رو شد. اگر مبلغ کسر شده، حداکثر ظرف ۷۲ ساعت "
                                    "به حساب شما بازمی‌گردد یا با پشتیبانی تماس بگیرید.")
            return redirect("payments:result", pk=payment.pk)

        payment.raw = {**payment.raw, "verify": res.raw}
        if not res.ok:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status", "raw", "updated_at"])
            return redirect("payments:result", pk=payment.pk)

        payment.ref_id, payment.card_pan, payment.verified_at = res.ref_id, res.card_pan, timezone.now()
        if order.status == Order.Status.PENDING and payment.amount == order.total:
            payment.status = Payment.Status.SUCCESS
            order.status, order.paid_at = Order.Status.PAID, timezone.now()
            order.save(update_fields=["status", "paid_at", "updated_at"])
            payment.save()
            issue_invoice(order, payment)
            transaction.on_commit(lambda: notify(order.user.mobile, token=order.code, token2="پرداخت‌شد"))
            AuditLog.log("payment_success", user=order.user, order=order.code, ref=res.ref_id)
        else:
            # سفارش در این فاصله منقضی/لغو شده است → وجه باید بازگردانده شود
            payment.status = Payment.Status.NEEDS_REFUND
            payment.save()
            AuditLog.log("payment_needs_refund", user=order.user, order=order.code, ref=res.ref_id)
    return redirect("payments:result", pk=payment.pk)


@login_required
def result(request, pk):
    payment = get_object_or_404(Payment.objects.select_related("order"), pk=pk, order__user=request.user)
    return render(request, "payments/result.html", {"payment": payment, "order": payment.order})


@login_required
def dummy_gateway(request, authority):
    """شبیه‌ساز درگاه — فقط در حالت توسعه."""
    if not settings.DEBUG:
        raise Http404
    payment = get_object_or_404(Payment, authority=authority, order__user=request.user)
    cb = reverse("payments:callback", args=[payment.pk])
    return render(request, "payments/dummy.html", {"payment": payment, "callback": cb})
