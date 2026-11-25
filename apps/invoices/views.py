from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from apps.core.utils import get_client_ip, mask_national_code, rate_limited

from .models import Invoice
from .services import qr_data_uri, verify_url


@login_required
def my_invoices(request):
    invoices = Invoice.objects.filter(order__user=request.user).select_related("order")
    return render(request, "invoices/list.html", {"invoices": invoices})


@login_required
def detail(request, number):
    qs = Invoice.objects.select_related("order")
    if not request.user.is_staff:
        qs = qs.filter(order__user=request.user)
    inv = get_object_or_404(qs, number=number)
    appt = getattr(inv.order, "appointment", None)
    return render(request, "invoices/detail.html", {
        "inv": inv, "qr": qr_data_uri(verify_url(inv)), "appt": appt,
        "pickup_qr": qr_data_uri(f"{inv.order.code}:{appt.pickup_code}") if appt else None,
        "masked_nc": inv.buyer_national_code,
    })


def verify(request, token):
    """استعلام عمومی اصالت فاکتور (با اسکن QR). فقط اطلاعات حداقلی نمایش داده می‌شود."""
    if rate_limited(f"invverify:{get_client_ip(request)}", 30, 600):
        return render(request, "invoices/verify.html", {"inv": None, "limited": True}, status=429)
    inv = Invoice.objects.filter(verify_token=token).first()
    return render(request, "invoices/verify.html", {
        "inv": inv, "masked_nc": mask_national_code(inv.buyer_national_code) if inv else ""})
