import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.utils import rate_limited

from .forms import PriceAlertForm
from .models import PriceAlert, User
from .price_alerts import (email_alerts_available, email_confirmation_message, email_digest,
                           email_token_valid, has_confirmed_email, send_email)

logger = logging.getLogger('nekooie')


def alert_context(request, form=None):
    page = Paginator(request.user.price_alerts.all(), 10).get_page(request.GET.get('alerts_page'))
    return {'alert_form': form or PriceAlertForm(user=request.user), 'alert_page': page,
            'email_alerts_enabled': email_alerts_available(), 'alert_email_confirmed': has_confirmed_email(request.user)}


def back_to_alerts():
    return redirect(reverse('accounts:dashboard') + '#price-alerts')


@login_required
@require_POST
def create(request):
    from .views import dashboard

    form = PriceAlertForm(request.POST, user=request.user)
    if form.is_valid():
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            active = user.price_alerts.filter(state__in=[PriceAlert.State.ACTIVE, PriceAlert.State.READY,
                                                         PriceAlert.State.SENDING])
            if active.count() >= 10:
                form.add_error(None, 'حداکثر ۱۰ هشدار هم‌زمان می‌توانید داشته باشید.')
            elif rate_limited(f'create-price-alert:{user.pk}', 30, 86400):
                form.add_error(None, 'سقف ثبت هشدار امروز تکمیل شده است.')
            else:
                PriceAlert.objects.create(user=user, **form.cleaned_data)
                messages.success(request, 'هشدار قیمت ثبت شد.')
                return back_to_alerts()
    return dashboard(request, alert_form=form)


@login_required
@require_http_methods(['GET', 'POST'])
def edit(request, pk):
    with transaction.atomic():
        alert = get_object_or_404(PriceAlert.objects.select_for_update(), user=request.user, pk=pk)
        if alert.state != PriceAlert.State.ACTIVE:
            messages.info(request, 'فقط هشدار در انتظار قیمت هدف قابل ویرایش است.')
            return back_to_alerts()
        form = PriceAlertForm(request.POST if request.method == 'POST' else None, user=request.user,
                              initial={'direction': alert.direction, 'target_toman': alert.target_toman,
                                       'channel': alert.channel})
        if request.method == 'POST' and form.is_valid():
            for field, value in form.cleaned_data.items():
                setattr(alert, field, value)
            alert.armed_at = timezone.now()
            alert.save(update_fields=['direction', 'channel', 'target_toman', 'armed_at'])
            messages.success(request, 'هشدار قیمت به‌روز شد.')
            return back_to_alerts()
    return render(request, 'accounts/edit_price_alert.html', {'form': form})


@login_required
@require_POST
def delete(request, pk):
    with transaction.atomic():
        alert = get_object_or_404(PriceAlert.objects.select_for_update(), user=request.user, pk=pk)
        if alert.state == PriceAlert.State.SENDING:
            messages.info(request, 'ارسال آغاز شده است. پس از تعیین وضعیت، هشدار قابل حذف خواهد بود.')
        else:
            alert.delete()
            messages.success(request, 'هشدار حذف شد.')
    return back_to_alerts()


@login_required
@require_POST
def request_email(request):
    user = request.user
    if not email_alerts_available() or not user.email:
        messages.error(request, 'برای تأیید نشانی، ایمیل پروفایل و سرویس ایمیل باید فعال باشند.')
    elif has_confirmed_email(user):
        messages.info(request, 'ایمیل شما قبلاً تأیید شده است.')
    elif (rate_limited(f'alert-email:{user.pk}', 3, 3600)
          or rate_limited(f'alert-recipient:{email_digest(user)}', 3, 3600)):
        messages.error(request, 'برای درخواست مجدد لینک تأیید، یک ساعت دیگر تلاش کنید.')
    else:
        subject, body = email_confirmation_message(user)
        try:
            accepted = send_email(subject, body, user.email) == 1
        except Exception as exc:
            logger.warning('Alert email confirmation request failed (%s)', type(exc).__name__)
            accepted = False
        if accepted:
            messages.success(request, 'لینک تأیید نشانی برای ارسال به سرویس ایمیل سپرده شد.')
        else:
            messages.error(request, 'ارسال لینک تأیید انجام نشد. بعداً دوباره تلاش کنید.')
    return back_to_alerts()


@login_required
@require_http_methods(['GET', 'POST'])
def confirm_email(request, token):
    user = request.user
    if not email_token_valid(token, user):
        raise Http404('لینک منقضی یا نامعتبر است.')
    if request.method == 'POST':
        if User.objects.filter(pk=user.pk, email=user.email).update(alert_email_hash=email_digest(user)):
            messages.success(request, 'ایمیل شما برای دریافت هشدار قیمت تأیید شد.')
        else:
            messages.error(request, 'ایمیل پروفایل تغییر کرده است. لینک جدید بگیرید.')
        return back_to_alerts()
    return render(request, 'accounts/confirm_alert_email.html')
