from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import Order
from .services import OrderError, cancel_order

GRACE = timedelta(minutes=20)  # فرصت برای کاربری که در صفحه درگاه است


@shared_task
def expire_unpaid_orders():
    n = 0
    qs = Order.objects.filter(status=Order.Status.PENDING, expires_at__lt=timezone.now() - GRACE)
    for order in qs.iterator():
        if order.payments.filter(status="initiated", created_at__gt=timezone.now() - GRACE).exists():
            continue
        try:
            cancel_order(order, reason="expired")
            n += 1
        except OrderError:
            pass
    return n
