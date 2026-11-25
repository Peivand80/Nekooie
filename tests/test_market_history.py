from datetime import datetime, time, timedelta
from decimal import Decimal

import jdatetime
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.pricing.history import backtest_result, homepage_series, months_before, parse_backtest
from apps.pricing.models import PriceItem, PriceSnapshot


class MarketHistoryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.today = timezone.localdate()
        self.start = months_before(self.today, 3)
        self.item = PriceItem.objects.create(symbol="gold18", title="طلای ۱۸ عیار", unit="rial")

    def quote(self, day, hour, price, source="manual"):
        quote = PriceSnapshot.objects.create(item=self.item, price=price, source=source)
        moment = timezone.make_aware(datetime.combine(day, time(hour)))
        PriceSnapshot.objects.filter(pk=quote.pk).update(created_at=moment)

    def test_budget_toman_and_actual_closing_quotes(self):
        self.quote(self.start, 9, 2000)
        self.quote(self.start, 15, 4000)
        self.quote(self.today - timedelta(days=2), 10, 3000)
        self.quote(self.today - timedelta(days=1), 10, 8000, "demo")
        response = self.client.get(reverse("pricing:calculator"), {"amount": "۲٬۰۰۰", "period": "3"})
        self.assertEqual(response.status_code, 200)
        result = response.context["backtest"]
        self.assertEqual(result["weight"], Decimal("5.0000"))
        self.assertEqual(result["value"], 1500)
        self.assertEqual(result["percent"], -25)
        self.assertFalse(result["is_today"])
        self.assertContains(response, "ارزش دارایی در آخرین تاریخ ثبت")
        self.assertContains(response, "<polyline")

    def test_missing_entry_or_later_quote_returns_message(self):
        self.quote(self.start + timedelta(days=1), 11, 4000)
        with self.assertRaisesMessage(ValueError, "تاریخ خرید"):
            backtest_result(Decimal(1000), self.start)
        with self.assertRaisesMessage(ValueError, "جدیدی"):
            backtest_result(Decimal(1000), self.start + timedelta(days=1))

    def test_custom_solar_date_and_budget_validation(self):
        solar = jdatetime.date.fromgregorian(date=self.start)
        amount, day = parse_backtest({"amount": "۱۲۳", "period": "custom", "start": str(solar)}, self.today)
        self.assertEqual((amount, day), (123, self.start))
        for params in [
            {"amount": "1e4"}, {"amount": "0"}, {"amount": "-1"},
            {"amount": "100", "period": "custom", "start": "۲۰۰۰/۹۹/۹۹"},
            {"amount": "100", "period": "other"},
        ]:
            with self.subTest(params=params), self.assertRaises(ValueError):
                parse_backtest(params, self.today)

    def test_home_cards_and_api_use_actual_market_history(self):
        day = self.today - timedelta(days=1)
        self.quote(day, 8, 3000)
        self.quote(day, 12, 3300)
        self.quote(day, 13, 5000, "demo")
        card, empty1, empty2 = homepage_series()
        self.assertTrue(card["shape"])
        self.assertEqual(card["price"], 3300)
        self.assertEqual(card["change"], 10)
        self.assertNotIn("price", empty1)
        self.assertNotIn("price", empty2)
        response = self.client.get(reverse("pricing:api_history", args=("gold18",)), {"days": 7})
        self.assertEqual([p["p"] for p in response.json()["points"]], [3000, 3300])

    @override_settings(DEBUG=True)
    def test_development_only_demo_is_labeled(self):
        day = self.today - timedelta(days=1)
        self.quote(day, 8, 3300, "demo")
        card = homepage_series()[0]
        self.assertTrue(card["demo"])
        self.assertIsNone(card["shape"])
