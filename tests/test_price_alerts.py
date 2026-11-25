from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import OTPCode, PriceAlert, User
from apps.accounts.price_alerts import deliver_alert, email_confirmation_message, has_confirmed_email, prepare_alerts
from apps.accounts.services import OTPError, send_otp, verify_otp
from apps.accounts.sms import SMSDeliveryUnknown, SmsIrSMS
from apps.pricing.models import PriceItem
from apps.pricing.tasks import fetch_prices


@override_settings(SMS_PROVIDER='smsir', SMS_API_KEY='test', SMS_OTP_TEMPLATE='11', SMS_PRICE_ALERT_TEMPLATE='12',
                   SMS_PRICE_ALERT_PARAM='Price', EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
                   DEFAULT_FROM_EMAIL='shop@example.test')
class PriceAlertTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('09120000001', email='a@example.test')
        self.client.force_login(self.user)
        self.item = PriceItem.objects.create(symbol='gold18', title='۱۸ عیار', unit='rial')

    def alert(self, direction='above', target=120, channel='sms'):
        return PriceAlert.objects.create(user=self.user, direction=direction, target_toman=target, channel=channel)

    def quote(self, price='1200.00', source='feed', when=None):
        PriceItem.objects.filter(pk=self.item.pk).update(last_source=source, last_price=Decimal(price),
                                                         last_updated=when or timezone.now())

    def test_threshold_comparison_units_and_nonmarket_quotes(self):
        above = self.alert('above', 120)
        below = self.alert('below', 120)
        future = self.alert('above', 121)
        self.quote(source='demo')
        prepare_alerts()
        self.quote(when=timezone.now() - timedelta(days=1))
        prepare_alerts()
        self.assertFalse(PriceAlert.objects.exclude(state='active').exists())
        self.quote('1200.01')
        prepare_alerts()
        above.refresh_from_db()
        self.assertEqual(above.state, 'ready')
        self.assertEqual(above.observed_rial, Decimal('1200.01'))
        below.refresh_from_db()
        self.assertEqual(below.state, 'active')
        self.quote('1200.00')
        prepare_alerts()
        below.refresh_from_db()
        future.refresh_from_db()
        self.assertEqual(below.state, 'ready')
        self.assertEqual(future.state, 'active')

    @patch('apps.pricing.tasks.fetch_all_feeds', return_value={})
    @patch('apps.pricing.tasks.send_price_alert.delay')
    @patch('apps.accounts.sms.requests.post')
    def test_poll_delivers_once_and_respects_smsir_case(self, post, enqueue, fetch):
        post.return_value.json.return_value = {'status': 1}
        alert = self.alert()
        self.quote()
        fetch_prices.run()
        enqueue.assert_called_once_with(alert.pk)
        deliver_alert(alert.pk)
        deliver_alert(alert.pk)
        alert.refresh_from_db()
        self.assertEqual(alert.state, 'accepted')
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.kwargs['json']['parameters'], [{'name': 'Price', 'value': '120'}])

    @patch.object(SmsIrSMS, 'send_price_alert', side_effect=SMSDeliveryUnknown('no response'))
    def test_uncertain_response_does_not_resend(self, send):
        alert = self.alert()
        self.quote()
        prepare_alerts()
        deliver_alert(alert.pk)
        deliver_alert(alert.pk)
        alert.refresh_from_db()
        self.assertEqual(alert.state, 'unknown')
        self.assertEqual(send.call_count, 1)

    def test_dashboard_rules_and_owner_checks(self):
        self.assertContains(self.client.get(reverse('accounts:dashboard')), 'ثبت هشدار یک‌باره')
        self.client.post(reverse('accounts:create_alert'), {'target_toman': '۱۲٬۰۰۰', 'direction': 'below', 'channel': 'sms'})
        alert = PriceAlert.objects.get()
        self.assertEqual(alert.target_toman, 12000)
        response = self.client.post(reverse('accounts:create_alert'), {'target_toman': '-5', 'channel': 'sms', 'direction': 'above'})
        self.assertContains(response, 'عدد صحیح مثبت')
        self.client.post(reverse('accounts:edit_alert', args=[alert.pk]), {'target_toman': '400', 'channel': 'sms', 'direction': 'above'})
        alert.refresh_from_db()
        self.assertEqual((alert.target_toman, alert.direction), (400, 'above'))
        other = User.objects.create_user('09120000002')
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse('accounts:delete_alert', args=[alert.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('accounts:edit_alert', args=[alert.pk])).status_code, 404)
        self.assertTrue(PriceAlert.objects.filter(pk=alert.pk).exists())

    @patch('apps.accounts.price_alerts.send_email', return_value=1)
    def test_email_ownership_and_sender(self, send):
        self.client.post(reverse('accounts:create_alert'), {'target_toman': 5, 'channel': 'email', 'direction': 'above'})
        self.assertFalse(PriceAlert.objects.exists())
        url = email_confirmation_message(self.user)[1].split('\n\n')[1].split('/account/')[1]
        path = '/account/' + url
        self.assertEqual(self.client.get(path).status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(has_confirmed_email(self.user))
        self.client.post(path)
        self.user.refresh_from_db()
        self.assertTrue(has_confirmed_email(self.user))
        self.client.post(reverse('accounts:create_alert'), {'target_toman': 5, 'channel': 'email', 'direction': 'above'})
        alert = PriceAlert.objects.get()
        self.quote()
        prepare_alerts()
        deliver_alert(alert.pk)
        send.assert_called_once()
        alert.refresh_from_db()
        self.assertEqual(alert.state, 'accepted')
        self.user.email = 'other@example.test'
        self.user.save()
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertFalse(has_confirmed_email(self.user))

    @override_settings(SMS_PROVIDER='disabled')
    def test_prelaunch_otp_service_is_closed(self):
        with self.assertRaises(OTPError):
            send_otp(self.user.mobile)
        with self.assertRaises(OTPError):
            verify_otp(self.user.mobile, '123456')
        self.assertFalse(OTPCode.objects.exists())
