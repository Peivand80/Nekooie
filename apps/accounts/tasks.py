from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import OTPCode


@shared_task
def purge_old_otps():
    """حذف کدهای تایید قدیمی‌تر از ۲۴ ساعت (کمینه‌سازی داده)."""
    return OTPCode.objects.filter(created_at__lt=timezone.now() - timedelta(days=1)).delete()[0]


@shared_task(ignore_result=True)
def send_price_alert(alert_id):
    from .price_alerts import deliver_alert

    deliver_alert(alert_id)
