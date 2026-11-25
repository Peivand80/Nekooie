"""One-shot alerts for the published gold18 market rate (stored in rials)."""
import logging
from datetime import timedelta
from decimal import ROUND_CEILING
from smtplib import SMTPRecipientsRefused, SMTPSenderRefused

from django.conf import settings
from django.core import signing
from django.core.mail import get_connection, send_mail
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings
from apps.core.templatetags.fa import jdate
from apps.core.utils import format_number, keyed_hash
from apps.pricing.models import PriceItem

from .models import PriceAlert
from .sms import SMSError, SMSDeliveryUnknown, get_sms, valid_template

logger = logging.getLogger('nekooie')
State = PriceAlert.State
EMAIL_SALT = 'nekooie.price-alert.email.v1'


def sms_alerts_available():
    provider = settings.SMS_PROVIDER
    return provider in ('smsir', 'kavenegar') and bool(settings.SMS_API_KEY) and valid_template(
        provider, getattr(settings, 'SMS_PRICE_ALERT_TEMPLATE', ''))


def email_alerts_available():
    return (settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'
            and settings.DEFAULT_FROM_EMAIL not in ('webmaster@localhost', 'noreply@localhost')
            and bool(settings.DEFAULT_FROM_EMAIL))


def email_digest(user):
    return keyed_hash(user.email.strip()) if user.email.strip() else ''


def has_confirmed_email(user):
    return bool(user.email and user.alert_email_hash == email_digest(user))


def available_channels(user):
    choices = []
    if sms_alerts_available():
        choices.append(PriceAlert.Channel.SMS)
    if email_alerts_available() and has_confirmed_email(user):
        choices.append(PriceAlert.Channel.EMAIL)
    return choices


def send_email(subject, body, recipient):
    return send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient],
                     connection=get_connection(timeout=10))


def email_confirmation_message(user):
    token = signing.dumps({'user': user.pk, 'email': email_digest(user)}, salt=EMAIL_SALT)
    url = settings.SITE_URL + reverse('accounts:confirm_alert_email', args=[token])
    return ('تأیید ایمیل هشدار قیمت | طلای نکویی',
            'برای دریافت هشدارهای درخواستی قیمت طلا، تا ۲۴ ساعت آینده در حساب خود وارد شوید و این نشانی را تأیید کنید.'
            f'\n\n{url}\n\nاگر این درخواست از شما نیست، می‌توانید این پیام را نادیده بگیرید.')


def email_token_valid(token, user):
    try:
        payload = signing.loads(token, salt=EMAIL_SALT, max_age=86400)
    except signing.BadSignature:
        return False
    return bool(user.email and payload == {'user': user.pk, 'email': email_digest(user)})


def prepare_alerts():
    now = timezone.now()
    # A lost worker might already have sent the message. Keep an explicit unknown state.
    PriceAlert.objects.filter(state=State.SENDING, delivery_started_at__lt=now - timedelta(minutes=5)).update(
        state=State.UNKNOWN)
    cutoff = now - timedelta(minutes=SiteSettings.load().price_stale_minutes)
    item = (PriceItem.objects.filter(symbol='gold18', unit=PriceItem.Unit.RIAL, is_active=True,
                                     last_updated__range=(cutoff, now), last_price__gt=0)
            .exclude(last_source__in=['', 'demo']).first())
    if not item:
        return
    toman = item.last_price / 10
    reached = (Q(direction=PriceAlert.Direction.ABOVE, target_toman__lte=int(toman))
               | Q(direction=PriceAlert.Direction.BELOW,
                   target_toman__gte=int(toman.to_integral_value(rounding=ROUND_CEILING))))
    PriceAlert.objects.filter(reached, state=State.ACTIVE, user__is_active=True, armed_at__lte=item.last_updated).update(
        state=State.READY, observed_at=item.last_updated, observed_rial=item.last_price)


def deliver_alert(alert_id):
    # Commit the claim before I/O. Redelivered Celery messages never send the same alert twice.
    claimed = PriceAlert.objects.filter(pk=alert_id, state=State.READY, user__is_active=True).update(
        state=State.SENDING, delivery_started_at=timezone.now())
    if not claimed:
        return
    alert = PriceAlert.objects.select_related('user').get(pk=alert_id)
    final = State.FAILED
    if alert.user.is_active and alert.channel in available_channels(alert.user):
        price = int(alert.observed_rial / 10)
        try:
            if alert.channel == PriceAlert.Channel.SMS:
                provider = get_sms()
                if settings.SMS_PROVIDER == 'smsir':
                    provider.send_price_alert(alert.user.mobile, settings.SMS_PRICE_ALERT_TEMPLATE, price)
                else:
                    provider.send_template(alert.user.mobile, settings.SMS_PRICE_ALERT_TEMPLATE, token=price)
                final = State.ACCEPTED
            else:
                message = (f'قیمت ثبت‌شده هر گرم طلای ۱۸ عیار در {jdate(alert.observed_at)} '
                           f'به {format_number(price)} تومان رسید.\n'
                           f'هدف شما {alert.get_direction_display()} {format_number(alert.target_toman)} تومان بود.')
                if send_email('هشدار قیمت طلای ۱۸ عیار | طلای نکویی', message, alert.user.email) == 1:
                    final = State.ACCEPTED
        except SMSDeliveryUnknown:
            final = State.UNKNOWN
        except (SMSError, SMTPRecipientsRefused, SMTPSenderRefused):
            final = State.FAILED
        except Exception as exc:
            # A connection failure can happen after remote acceptance. Avoid sending again automatically.
            logger.warning('Price alert %s has no confirmed delivery response (%s)', alert.pk, type(exc).__name__)
            final = State.UNKNOWN
    PriceAlert.objects.filter(pk=alert_id, state=State.SENDING).update(state=final)
