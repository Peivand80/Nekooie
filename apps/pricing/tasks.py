from celery import shared_task

from apps.accounts.models import PriceAlert
from apps.accounts.price_alerts import prepare_alerts
from apps.accounts.tasks import send_price_alert

from .services import fetch_all_feeds


@shared_task(ignore_result=True, soft_time_limit=50)
def fetch_prices():
    result = fetch_all_feeds()
    prepare_alerts()
    # Queue only durable READY rows. The following tick recovers a broker interruption.
    ready = PriceAlert.objects.filter(state=PriceAlert.State.READY).order_by('observed_at', 'id')
    for alert_id in ready.values_list('id', flat=True)[:200]:
        send_price_alert.delay(alert_id)
    return result
