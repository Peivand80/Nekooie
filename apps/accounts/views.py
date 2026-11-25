import json

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.core.models import AuditLog
from apps.core.utils import get_client_ip, mask_mobile, rate_limited

from .forms import ContactPrefsForm, MobileForm, OTPForm, ProfileForm
from .kyc import get_kyc
from .models import User
from .services import OTPError, send_otp, seconds_until_resend, verify_otp


def _safe_next(request, url):
    if url and url_has_allowed_host_and_scheme(url, {request.get_host()}, require_https=request.is_secure()):
        return url
    return None


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")
    nxt = _safe_next(request, request.GET.get("next"))
    if nxt:
        request.session["login_next"] = nxt
    form = MobileForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ip = get_client_ip(request)
        mobile = form.cleaned_data["mobile"]
        if rate_limited(f"otp-ip:{ip}", 10, 3600) or rate_limited(f"otp-m:{mobile}", 6, 3600):
            messages.error(request, "تعداد درخواست‌ها زیاد است. لطفاً بعداً تلاش کنید.")
        else:
            try:
                send_otp(mobile, ip=ip)
                request.session["otp_mobile"] = mobile
                AuditLog.log("otp_sent", request, mobile=mask_mobile(mobile))
                return redirect("accounts:verify")
            except OTPError as e:
                if seconds_until_resend(mobile):  # کد قبلی هنوز معتبر است
                    request.session["otp_mobile"] = mobile
                    messages.info(request, str(e))
                    return redirect("accounts:verify")
                messages.error(request, str(e))
    return render(request, "accounts/login.html", {"form": form})


def verify_view(request):
    mobile = request.session.get("otp_mobile")
    if not mobile:
        return redirect("accounts:login")
    form = OTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ip = get_client_ip(request)
        if rate_limited(f"verify-ip:{ip}", 30, 3600):
            messages.error(request, "تلاش‌های زیاد. بعداً تلاش کنید.")
        else:
            try:
                if verify_otp(mobile, form.cleaned_data["code"]):
                    with transaction.atomic():
                        user, created = User.objects.get_or_create(mobile=mobile)
                        if created:
                            user.set_unusable_password()
                            user.save()
                    if not user.is_active:
                        messages.error(request, "حساب کاربری شما غیرفعال است.")
                        return redirect("accounts:login")
                    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                    request.session.pop("otp_mobile", None)
                    AuditLog.log("login", request, new_user=created)
                    if not user.profile_complete:
                        return redirect("accounts:complete_profile")
                    return redirect(request.session.pop("login_next", None) or "accounts:dashboard")
                form.add_error("code", "کد وارد شده صحیح نیست.")
                AuditLog.log("otp_failed", request, mobile=mask_mobile(mobile))
            except OTPError as e:
                form.add_error("code", str(e))
    return render(request, "accounts/verify.html", {
        "form": form, "mobile": mobile, "resend_in": seconds_until_resend(mobile)})


@require_POST
def resend_view(request):
    mobile = request.session.get("otp_mobile")
    if not mobile:
        return redirect("accounts:login")
    if rate_limited(f"otp-ip:{get_client_ip(request)}", 10, 3600):
        messages.error(request, "تعداد درخواست‌ها زیاد است.")
    else:
        try:
            send_otp(mobile, ip=get_client_ip(request))
            messages.success(request, "کد جدید ارسال شد.")
        except OTPError as e:
            messages.error(request, str(e))
    return redirect("accounts:verify")


@require_POST
def logout_view(request):
    AuditLog.log("logout", request)
    logout(request)
    return redirect("core:home")


@login_required
def complete_profile(request):
    user = request.user
    if user.is_kyc_verified:
        return redirect("accounts:dashboard")
    initial = {"first_name": user.first_name, "last_name": user.last_name, "email": user.email}
    form = ProfileForm(request.POST or None, user=user, initial=initial)
    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        user.first_name, user.last_name = cd["first_name"], cd["last_name"]
        user.set_national_code(cd["national_code"])
        user.birth_date = cd["birth_date"]
        user.email = cd["email"]
        user.marketing_opt_in = cd["marketing_opt_in"]
        user.accepted_terms_at = timezone.now()
        result = get_kyc().verify(user)
        if result.ok:
            user.kyc_status, user.kyc_verified_at = User.KYC.VERIFIED, timezone.now()
            messages.success(request, result.message)
        elif result.pending:
            user.kyc_status = User.KYC.PENDING
            messages.info(request, result.message)
        else:
            user.kyc_status = User.KYC.REJECTED
            user.kyc_note = result.message
            messages.error(request, result.message)
        user.save()
        AuditLog.log("kyc_submitted", request, status=user.kyc_status)
        return redirect(request.session.pop("login_next", None) or "accounts:dashboard")
    return render(request, "accounts/complete_profile.html", {"form": form})


@login_required
def dashboard(request, *, alert_form=None):
    from .alert_views import alert_context
    from apps.appointments.models import Appointment
    from apps.shop.models import Order

    orders = Order.objects.filter(user=request.user).order_by("-created_at")
    upcoming = (Appointment.objects.filter(order__user=request.user, start__gte=timezone.now(),
                                           status=Appointment.Status.BOOKED,
                                           order__status__in=["paid", "ready"])
                .select_related("branch", "order").order_by("start")[:3])
    stats = {
        "orders": orders.count(),
        "paid": orders.filter(status__in=["paid", "ready", "delivered"]).count(),
        "grams": sum((o.total_weight for o in orders.filter(status__in=["paid", "ready", "delivered"])), 0),
    }
    return render(request, "accounts/dashboard.html", {
        "orders": orders[:5], "upcoming": upcoming, "stats": stats, **alert_context(request, alert_form)})


@login_required
def profile(request):
    form = ContactPrefsForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات ذخیره شد.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"form": form})


@login_required
def export_my_data(request):
    """حق دسترسی کاربر به داده‌های خودش (حریم خصوصی)."""
    u = request.user
    data = {
        "mobile": u.mobile, "first_name": u.first_name, "last_name": u.last_name,
        "national_code": u.national_code, "birth_date": str(u.birth_date or ""), "email": u.email,
        "kyc_status": u.kyc_status, "date_joined": u.date_joined.isoformat(),
        "price_alerts": list(u.price_alerts.values("target_toman", "direction", "channel", "state")),
        "orders": [
            {"code": o.code, "status": o.status, "total_rial": o.total, "created": o.created_at.isoformat()}
            for o in u.orders.all()
        ],
    }
    AuditLog.log("data_export", request)
    resp = HttpResponse(json.dumps(data, ensure_ascii=False, indent=2), content_type="application/json")
    resp["Content-Disposition"] = 'attachment; filename="my-nekooie-data.json"'
    return resp


@login_required
@require_POST
def deactivate_account(request):
    """غیرفعال‌سازی حساب. سوابق مالی/فاکتورها طبق قانون مالیات نگه‌داری می‌شوند."""
    u = request.user
    u.is_active = False
    u.marketing_opt_in = False
    u.alert_email_hash = ""
    u.email = ""
    with transaction.atomic():
        u.save(update_fields=["is_active", "marketing_opt_in", "email", "alert_email_hash"])
        u.price_alerts.exclude(state="sending").delete()
    AuditLog.log("account_deactivated", request)
    logout(request)
    messages.info(request, "حساب شما غیرفعال شد. سوابق مالی طبق الزامات قانونی نگه‌داری می‌شود.")
    return redirect("core:home")
