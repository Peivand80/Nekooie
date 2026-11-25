from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.accounts.sms import notify

from .models import Appointment


@shared_task
def send_reminders():
    """یادآوری پیامکی ۳ ساعت قبل از نوبت تحویل."""
    now = timezone.now()
    qs = Appointment.objects.filter(status="booked", reminded=False, start__gt=now,
                                    start__lte=now + timedelta(hours=3),
                                    order__status__in=["paid", "ready"]).select_related("order__user")
    n = 0
    for a in qs:
        t = timezone.localtime(a.start).strftime("%H:%M")
        notify(a.order.user.mobile, token=a.order.code, token2=t, token3=a.pickup_code)
        a.reminded = True
        a.save(update_fields=["reminded"])
        n += 1
    return n
