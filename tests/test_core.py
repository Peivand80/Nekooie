"""
تست‌های اصلی — اجرا:
    python manage.py test --settings=config.settings.test
"""
import json
from datetime import time, timedelta
from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import OTPCode, User
from apps.appointments.models import Appointment, WorkingHours
from apps.appointments.services import candidate_slots, suggest
from apps.core.models import Branch, SiteSettings
from apps.core.utils import is_valid_national_code, keyed_hash, normalize_mobile, number_to_words
from apps.invoices.models import Invoice
from apps.pricing.calculator import convert_weight, gram18_from_mesghal, price_breakdown, weight_for_budget
from apps.pricing.models import PriceItem
from apps.pricing.services import json_path, record_price
from apps.shop.models import Order, Product
from apps.shop.services import OrderError, create_order


class UtilsTests(TestCase):
    def test_national_code(self):
        self.assertTrue(is_valid_national_code("0499370899"))
        self.assertTrue(is_valid_national_code("۰۴۹۹۳۷۰۸۹۹"))
        self.assertFalse(is_valid_national_code("1111111111"))
        self.assertFalse(is_valid_national_code("0499370898"))

    def test_mobile(self):
        self.assertEqual(normalize_mobile("+98 912 123 4567"), "09121234567")
        self.assertEqual(normalize_mobile("۰۹۱۲۱۲۳۴۵۶۷"), "09121234567")

    def test_words(self):
        self.assertEqual(number_to_words(1250000), "یک میلیون و دویست و پنجاه هزار")

    def test_json_path(self):
        data = {"gold": [{"symbol": "A", "price": "10"}, {"symbol": "B", "price": "20"}], "x": {"y": [1, 2]}}
        self.assertEqual(json_path(data, "gold[symbol=B].price"), "20")
        self.assertEqual(json_path(data, "x.y.1"), 2)


class CalculatorTests(TestCase):
    def test_breakdown_vat_only_on_wage_and_profit(self):
        b = price_breakdown(10, 100_000_000, 750, wage_pct=10, profit_pct=7, vat_pct=10)
        self.assertEqual(b.gold_value, 1_000_000_000)
        self.assertEqual(b.wage, 100_000_000)
        self.assertEqual(b.profit, 77_000_000)
        self.assertEqual(b.vat, 17_700_000)  # (100M + 77M) × 10٪
        self.assertEqual(b.total, 1_194_700_000)

    def test_budget_inverse(self):
        w = weight_for_budget(1_194_700_000, 100_000_000, 750, 10, 0, 7, 10)
        self.assertEqual(w, Decimal("10.000"))

    def test_units(self):
        self.assertAlmostEqual(float(convert_weight(1, "mesghal", "gram")), 4.6083, places=4)
        self.assertAlmostEqual(float(gram18_from_mesghal(43318)), 10000, places=0)


def make_world():
    call_command("seed_demo", "--demo-prices", verbosity=0)
    b = Branch.objects.first()
    WorkingHours.objects.all().delete()
    for wd in range(7):
        WorkingHours.objects.create(branch=b, weekday=wd, open_time=time(0, 0), close_time=time(23, 40),
                                    slot_minutes=20, capacity_per_slot=2)
    s = SiteSettings.load()
    s.min_prepare_minutes = 0
    s.save()
    return b


def verified_user(mobile="09121234567", nc="0499370899"):
    u = User.objects.create_user(mobile, first_name="علی", last_name="محمدی")
    u.set_national_code(nc)
    u.kyc_status = User.KYC.VERIFIED
    u.save()
    return u


class PriceGuardTests(TestCase):
    def test_jump_rejected(self):
        item = PriceItem.objects.create(symbol="t", title="t", last_price=Decimal(100), max_jump_percent=5,
                                        last_updated=timezone.now())
        self.assertFalse(record_price(item, Decimal(120), "x"))
        self.assertTrue(record_price(item, Decimal(103), "x"))


class AuthFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        make_world()

    def test_otp_login_and_kyc(self):
        r = self.client.post(reverse("accounts:login"), {"mobile": "09351112233"})
        self.assertRedirects(r, reverse("accounts:verify"))
        otp = OTPCode.objects.get(mobile="09351112233")
        # کد واقعی را نداریم؛ هش را با کد معلوم جایگزین می‌کنیم
        otp.code_hash = keyed_hash("09351112233:123456")
        otp.save()
        r = self.client.post(reverse("accounts:verify"), {"code": "000000"})
        self.assertContains(r, "صحیح نیست")
        r = self.client.post(reverse("accounts:verify"), {"code": "۱۲۳۴۵۶"})
        self.assertRedirects(r, reverse("accounts:complete_profile"))
        r = self.client.post(reverse("accounts:complete_profile"), {
            "first_name": "سارا", "last_name": "احمدی", "national_code": "0499370899",
            "birth_date": "1370/05/20", "accept_terms": "on"})
        u = User.objects.get(mobile="09351112233")
        self.assertEqual(u.kyc_status, "pending")  # ارائه‌دهنده local → بررسی دستی
        # کد ملی در دیتابیس رمزنگاری شده است
        from django.db import connection
        with connection.cursor() as c:
            c.execute("SELECT national_code FROM accounts_user WHERE id=%s", [u.pk])
            self.assertNotIn("0499370899", c.fetchone()[0])
        self.assertEqual(u.national_code, "0499370899")

    def test_otp_attempt_limit(self):
        self.client.post(reverse("accounts:login"), {"mobile": "09351112233"})
        for _ in range(5):
            self.client.post(reverse("accounts:verify"), {"code": "999999"})
        r = self.client.post(reverse("accounts:verify"), {"code": "999999"})
        self.assertContains(r, "بیش از حد")


class OrderFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.branch = make_world()
        self.user = verified_user()
        self.product = Product.objects.get(slug="melted-18k")
        self.client.force_login(self.user)

    def test_full_purchase_flow(self):
        stock_before = self.product.stock_weight
        r = self.client.post(reverse("shop:order_create"), {"product": self.product.pk, "weight": "2.5"})
        order = Order.objects.get(user=self.user)
        self.assertRedirects(r, reverse("appointments:choose", args=[order.code]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_weight, stock_before - Decimal("2.5"))  # رزرو موجودی

        r = self.client.get(reverse("appointments:choose", args=[order.code]))
        self.assertEqual(r.status_code, 200)
        slot = r.context["suggested"][0]
        r = self.client.post(reverse("appointments:choose", args=[order.code]),
                             {"branch": self.branch.pk, "slot": slot.start.isoformat()})
        self.assertRedirects(r, reverse("payments:review", args=[order.code]))

        r = self.client.post(reverse("payments:start", args=[order.code]), {"accept": "1"})
        payment = order.payments.get()
        self.assertEqual(payment.amount, order.total)
        r = self.client.get(reverse("payments:callback", args=[payment.pk]),
                            {"Authority": payment.authority, "Status": "OK"})
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        inv = Invoice.objects.get(order=order)
        self.assertTrue(inv.number.endswith("000001"))
        self.assertEqual(inv.gold_value + inv.wage + inv.commission + inv.profit + inv.vat, inv.total)

        # تکرار callback نباید دوباره پرداخت/فاکتور بسازد
        self.client.get(reverse("payments:callback", args=[payment.pk]),
                        {"Authority": payment.authority, "Status": "OK"})
        self.assertEqual(Invoice.objects.count(), 1)

        r = self.client.get(reverse("invoices:detail", args=[inv.number]))
        self.assertContains(r, "صورتحساب")
        r = self.client.get(reverse("invoices:verify", args=[inv.verify_token]))
        self.assertContains(r, "فاکتور معتبر است")

    def test_other_user_cannot_see_order(self):
        order = create_order(self.user, self.product.pk, "1")
        other = verified_user("09129998877", "0013542419")
        self.client.force_login(other)
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 404)

    def test_unverified_cannot_order(self):
        self.user.kyc_status = "pending"
        self.user.save()
        with self.assertRaises(OrderError):
            create_order(self.user, self.product.pk, "1")

    def test_stock_and_daily_limit(self):
        with self.assertRaises(OrderError):
            create_order(self.user, self.product.pk, "60")  # بیش از حداکثر وزن
        s = SiteSettings.load()
        s.max_daily_grams_per_user = Decimal("3")
        s.save()
        create_order(self.user, self.product.pk, "2")
        with self.assertRaises(OrderError):
            create_order(self.user, self.product.pk, "2")

    def test_stale_price_blocks_order(self):
        PriceItem.objects.filter(symbol="gold18").update(last_updated=timezone.now() - timedelta(hours=2))
        with self.assertRaises(OrderError):
            create_order(self.user, self.product.pk, "1")

    def test_cancel_releases_stock(self):
        before = Product.objects.get(pk=self.product.pk).stock_weight
        order = create_order(self.user, self.product.pk, "3")
        self.client.post(reverse("shop:order_cancel", args=[order.code]))
        self.assertEqual(Product.objects.get(pk=self.product.pk).stock_weight, before)


class SlotTests(TestCase):
    def test_suggestions_prefer_quiet_slots(self):
        b = make_world()
        slots = candidate_slots(b, days=1)
        self.assertTrue(slots)
        picks = suggest(slots)
        self.assertLessEqual(len(picks), 6)
        # پر کردن یک نوبت → نباید در نوبت‌های آزاد باشد
        u = verified_user()
        target = slots[0]
        o1 = Order.objects.create(user=u, gram18_price=1, price_source="t", price_time=timezone.now(),
                                  vat_percent=10, expires_at=timezone.now())
        u2 = User.objects.create_user("09120000001")
        o2 = Order.objects.create(user=u2, gram18_price=1, price_source="t", price_time=timezone.now(),
                                  vat_percent=10, expires_at=timezone.now())
        for o in (o1, o2):
            Appointment.objects.create(order=o, branch=b, start=target.start, end=target.end)
        starts = {s.start for s in candidate_slots(b, days=1)}
        self.assertNotIn(target.start, starts)


class ChatbotTests(TestCase):
    def setUp(self):
        cache.clear()
        make_world()

    def ask(self, msg):
        r = self.client.post(reverse("chatbot:api"), json.dumps({"message": msg}), content_type="application/json")
        return r.json()

    def test_intents(self):
        self.assertEqual(self.ask("سلام")["intent"], "greeting")
        self.assertEqual(self.ask("قیمت طلای ۱۸ عیار چنده؟")["intent"], "price")
        self.assertEqual(self.ask("۵ گرم طلا چند میشه؟")["intent"], "weight_price")
        self.assertEqual(self.ask("با ۲۰ میلیون تومان چقدر طلا میشه خرید؟")["intent"], "budget")
        self.assertEqual(self.ask("ساعت کاری شما؟")["intent"], "info")
        self.assertEqual(self.ask("امکان مرجوع کردن هست؟")["intent"], "faq")


class SecurityHeaderTests(TestCase):
    def test_csp_and_nosniff(self):
        make_world()
        r = self.client.get("/")
        self.assertIn("default-src 'self'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
