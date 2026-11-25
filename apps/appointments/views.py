from collections import OrderedDict

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.core.models import AuditLog, Branch
from apps.core.utils import to_latin_digits
from apps.shop.models import Order

from .models import Appointment
from .services import BookingError, book, candidate_slots, suggest


@login_required
def choose(request, code):
    order = get_object_or_404(Order, code=code, user=request.user)
    if order.status not in (Order.Status.PENDING, Order.Status.PAID, Order.Status.READY):
        messages.error(request, "برای این سفارش امکان تعیین نوبت وجود ندارد.")
        return redirect(order.get_absolute_url())
    branches = Branch.objects.filter(is_active=True)
    if not branches:
        messages.error(request, "شعبه فعالی تعریف نشده است.")
        return redirect(order.get_absolute_url())
    try:
        branch = branches.get(pk=int(request.GET.get("branch") or request.POST.get("branch") or branches[0].pk))
    except (Branch.DoesNotExist, ValueError):
        branch = branches[0]

    if request.method == "POST":
        try:
            appt = book(order, branch.pk, request.POST.get("slot", ""))
            AuditLog.log("appointment_booked", request, order=order.code, start=appt.start.isoformat())
            if order.status == Order.Status.PENDING:
                return redirect("payments:review", code=order.code)
            messages.success(request, "زمان مراجعه به‌روزرسانی شد.")
            return redirect(order.get_absolute_url())
        except BookingError as e:
            messages.error(request, str(e))

    slots = candidate_slots(branch)
    days = OrderedDict()
    for sl in slots:
        days.setdefault(timezone.localtime(sl.start).date(), []).append(sl)
    return render(request, "appointments/choose.html", {
        "order": order, "branch": branch, "branches": branches,
        "suggested": suggest(slots), "days": days,
        "current": getattr(order, "appointment", None),
    })


@staff_member_required
def desk(request):
    """میز تحویل شعبه: کارمند کد تحویل را وارد می‌کند، هویت را با کارت ملی تطبیق می‌دهد و تحویل را ثبت می‌کند."""
    appt = None
    code = to_latin_digits(request.POST.get("pickup_code") or request.GET.get("pickup_code") or "").strip()
    order_code = (request.POST.get("order_code") or request.GET.get("order_code") or "").strip().upper()
    if code and order_code:
        appt = (Appointment.objects.select_related("order__user", "branch")
                .filter(pickup_code=code, order__code=order_code).first())
        if not appt:
            messages.error(request, "کد تحویل یا کد سفارش نادرست است.")
            AuditLog.log("desk_lookup_failed", request, order=order_code)
    if appt and request.method == "POST" and request.POST.get("action") == "deliver":
        if not request.POST.get("id_checked"):
            messages.error(request, "تطبیق کارت ملی تحویل‌گیرنده الزامی است.")
        else:
            with transaction.atomic():
                order = Order.objects.select_for_update().get(pk=appt.order_id)
                if order.status in (Order.Status.PAID, Order.Status.READY):
                    order.status, order.delivered_at, order.delivered_by = (
                        Order.Status.DELIVERED, timezone.now(), request.user)
                    order.save(update_fields=["status", "delivered_at", "delivered_by", "updated_at"])
                    appt.status = Appointment.Status.DONE
                    appt.save(update_fields=["status", "updated_at"])
                    AuditLog.log("order_delivered", request, order=order.code)
                    messages.success(request, f"سفارش {order.code} تحویل شد.")
                    return redirect("appointments:desk")
                messages.error(request, f"وضعیت سفارش «{order.get_status_display()}» است و قابل تحویل نیست.")
    today = timezone.localdate()
    todays = (Appointment.objects.filter(start__date=today, status__in=["booked", "checked_in"])
              .select_related("order__user", "branch").order_by("start"))
    return render(request, "appointments/desk.html", {"appt": appt, "todays": todays})
