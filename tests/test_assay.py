from decimal import Decimal
from types import SimpleNamespace

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.invoices.services import issue_invoice
from apps.shop.models import Product
from apps.shop.price_shares import price_shares
from apps.shop.services import create_order
from tests.test_core import make_world, verified_user


class ShareTests(SimpleTestCase):
    def test_rounding_and_missing_amounts(self):
        amounts = SimpleNamespace(total=3, gold_value=1, wage=1, commission=1, profit=0, vat=0)
        shares = price_shares(amounts)
        self.assertEqual([s["width"] for s in shares], [334, 333, 333, 0, 0])
        self.assertEqual(sum(Decimal(s["percent"]) for s in shares), Decimal(100))
        self.assertEqual(shares[-1]["x"], 0)
        amounts.total = 0
        self.assertFalse(price_shares(amounts))
        amounts.total = 7
        self.assertFalse(price_shares(amounts))


class AssayFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        make_world()
        self.user = verified_user()
        self.client.force_login(self.user)
        self.product = Product.objects.get(slug="melted-18k")
        self.product.assay_code = "001X"
        self.product.assay_lab = "آزمایشگاه نمونه"
        self.product.assay_fineness = Decimal("749.875")
        self.product.save()

    def test_assay_is_frozen_before_and_after_payment(self):
        order = create_order(self.user, self.product.pk, "1")
        self.product.assay_code = "002Y"
        self.product.save()
        self.assertEqual(order.items.get().assay_passport["code"], "001X")
        inv = issue_invoice(order)
        self.assertEqual(inv.lines[0]["assay_passport"]["fineness"], "749.875")
        self.assertEqual(inv.lines[0]["assay_passport"]["code"], "001X")
        for page, code in ((self.product.get_absolute_url(), "002Y"), (order.get_absolute_url(), "001X"),
                           (inv.get_absolute_url(), "001X")):
            self.assertContains(self.client.get(page), code)
        # Old invoices may lack the JSON key. Render their original totals and no new assay.
        line = inv.lines[0].copy()
        del line["assay_passport"]
        inv.lines = [line]
        inv.save(update_fields=["lines"])
        response = self.client.get(inv.get_absolute_url())
        self.assertContains(response, inv.number)
        self.assertNotContains(response, "002Y")

    def test_quote_uses_real_rial_amounts(self):
        result = self.client.get(reverse("shop:api_quote"), {"product": self.product.pk, "weight": 1}).json()
        self.assertEqual(sum(p["width"] for p in result["shares"]), 1000)
        self.assertEqual(len(result["shares"]), 5)
        breakdown = result["breakdown"]
        self.assertEqual(sum(breakdown[p["key"]] for p in result["shares"]), breakdown["total"])

    def test_partial_passport_cannot_be_published_by_admin(self):
        self.product.assay_lab = ""
        with self.assertRaises(ValidationError):
            self.product.full_clean()
