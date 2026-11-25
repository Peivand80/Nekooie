from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import OTPCode
from apps.shop.models import Order


class PublicCatalogTests(TestCase):
    @override_settings(SMS_PROVIDER="disabled", PAYMENT_GATEWAY="disabled")
    def test_public_pages_before_provider_approval(self):
        self.assertContains(self.client.get(reverse("accounts:login")), "ورود با کد یک‌بارمصرف")
        self.assertEqual(self.client.get(reverse("shop:products")).status_code, 200)
        for name in ("accounts:login", "accounts:verify", "accounts:resend", "shop:order_create"):
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name), {"mobile": "09120000001"}).status_code, 503)
        self.assertFalse(OTPCode.objects.exists())
        self.assertFalse(Order.objects.exists())

    @override_settings(SMS_PROVIDER="console", PAYMENT_GATEWAY="disabled")
    def test_login_can_open_before_checkout(self):
        self.assertContains(self.client.get(reverse("accounts:login")), "دریافت کد تایید")
        self.assertEqual(self.client.post(reverse("shop:order_create")).status_code, 503)
