"""
داده‌های اولیه: نمادهای قیمت، نرخ فروشگاه، محصولات نمونه، شعبه، ساعات کاری، پرسش‌های متداول و مطلب نمونه.
اجرا:  python manage.py seed_demo            (فقط داده‌های پایه)
       python manage.py seed_demo --demo-prices   (+ قیمت‌های آزمایشی و تاریخچه برای توسعه)
"""
import random
from datetime import time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.appointments.models import WorkingHours
from apps.blog.models import Category, Post
from apps.chatbot.models import FAQ
from apps.core.models import Branch, SiteSettings
from apps.pricing.models import PriceItem, PriceSnapshot, ShopRate
from apps.shop.models import Product

PRICE_ITEMS = [
    # symbol, title, category, unit, ayar, sort, demo price (rial / usd)
    ("gold18", "طلای ۱۸ عیار (هر گرم)", "gold", "rial", 750, 1, 105_000_000),
    ("gold24", "طلای ۲۴ عیار (هر گرم)", "gold", "rial", 999, 2, 140_000_000),
    ("mesghal", "مثقال طلا (مظنه آب‌شده)", "gold", "rial", 705, 3, 455_000_000),
    ("coin_emami", "سکه امامی", "coin", "rial", 900, 10, 1_150_000_000),
    ("coin_bahar", "سکه بهار آزادی", "coin", "rial", 900, 11, 1_080_000_000),
    ("coin_half", "نیم سکه", "coin", "rial", 900, 12, 620_000_000),
    ("coin_quarter", "ربع سکه", "coin", "rial", 900, 13, 380_000_000),
    ("coin_gerami", "سکه گرمی", "coin", "rial", 900, 14, 205_000_000),
    ("ounce", "انس جهانی طلا", "global", "usd", None, 20, 4_050),
    ("usd", "دلار آمریکا (بازار آزاد)", "currency", "rial", None, 30, 1_150_000),
]

FAQS = [
    ("طلای آب‌شده چیست؟", "آب‌شده, آبشده, چیست, تعریف",
     "طلای آب‌شده، طلای ذوب‌شده و استاندارد (معمولاً ۱۸ عیار) است که بدون اجرت ساخت عرضه می‌شود و برای "
     "سرمایه‌گذاری کم‌هزینه‌تر از زیورآلات است."),
    ("آیا طلا را حضوری تحویل می‌گیرم؟", "تحویل, حضوری, پست, ارسال",
     "بله. طبق ضوابط، طلا به‌صورت فیزیکی و حضوری به خود خریدار با ارائه کارت ملی و کد تحویل، در زمانی که هنگام "
     "خرید انتخاب کرده‌اید تحویل داده می‌شود."),
    ("قیمت چطور تعیین می‌شود؟", "قیمت, نرخ, تعیین, اتحادیه, مرجع",
     "قیمت مرجع به‌صورت لحظه‌ای از منبع معتبر بازار دریافت می‌شود و پس از ثبت سفارش، برای چند دقیقه قفل می‌شود تا "
     "با همان مبلغ پرداخت کنید."),
    ("آیا امکان لغو یا مرجوعی وجود دارد؟", "لغو, مرجوع, بازگشت, پس دادن, کنسل",
     "تا پیش از پرداخت می‌توانید سفارش را لغو کنید. پس از پرداخت، با توجه به نوسان قیمت طلا، امکان فروش مجدد "
     "به فروشگاه با نرخ روز وجود دارد؛ جزئیات در صفحه قوانین آمده است."),
    ("اطلاعات من امن است؟", "امنیت, حریم, اطلاعات, کد ملی, امن",
     "کد ملی شما به‌صورت رمزنگاری‌شده ذخیره می‌شود، ارتباط سایت با HTTPS است و اطلاعات شما در اختیار هیچ شخص "
     "ثالثی (جز مراجع قانونی) قرار نمی‌گیرد."),
    ("حداقل خرید چقدر است؟", "حداقل, کمترین, مقدار, چند گرم",
     "حداقل خرید طلای آب‌شده نیم گرم است. سقف خرید روزانه هر کاربر نیز در تنظیمات فروشگاه مشخص شده است."),
]


class Command(BaseCommand):
    help = "ایجاد داده‌های اولیه و نمونه"

    def add_arguments(self, parser):
        parser.add_argument("--demo-prices", action="store_true", help="ثبت قیمت و تاریخچه آزمایشی (فقط توسعه)")

    def handle(self, *args, **opts):
        if opts['demo_prices'] and not (settings.DEBUG or getattr(settings, "ALLOW_DEMO_PRICES", False)):
            raise CommandError('داده آزمایشی فقط در محیط توسعه مجاز است.')
        SiteSettings.load()
        items = {}
        for sym, title, cat, unit, ayar, sort, demo in PRICE_ITEMS:
            item, _ = PriceItem.objects.update_or_create(symbol=sym, defaults=dict(
                title=title, category=cat, unit=unit, ayar=ayar, sort=sort))
            items[sym] = (item, demo)
        ShopRate.objects.get_or_create(title="طلای آب‌شده ۱۸ عیار", defaults={"base_item": items["gold18"][0]})

        if opts["demo_prices"]:
            self._demo_prices(items)

        branch, _ = Branch.objects.get_or_create(name="شعبه مرکزی", defaults={
            "address": "کرمان، خیابان امام", "phone": ""})
        if not branch.hours.exists():
            for wd in range(0, 5):  # شنبه تا چهارشنبه
                WorkingHours.objects.create(branch=branch, weekday=wd, open_time=time(10), close_time=time(13, 30))
                WorkingHours.objects.create(branch=branch, weekday=wd, open_time=time(15), close_time=time(19))
            WorkingHours.objects.create(branch=branch, weekday=5, open_time=time(10), close_time=time(14))

        products = [
            dict(title="طلای آب‌شده ۱۸ عیار", slug="melted-18k", kind="melted", ayar=750, sold_by_weight=True,
                 commission_percent=Decimal("0.5"), stock_weight=Decimal("500"), is_featured=True, sort=1,
                 min_weight=Decimal("0.5"), max_weight=Decimal("50"), weight_step=Decimal("0.1"),
                 short_description="بدون اجرت ساخت، با فاکتور رسمی و تحویل حضوری"),
            dict(title="شمش طلای ۱ گرمی ۲۴ عیار", slug="bar-1g", kind="bar", ayar=995, sold_by_weight=False,
                 fixed_weight=Decimal("1"), wage_percent=Decimal("3"), stock_qty=40, is_featured=True, sort=2,
                 short_description="شمش استاندارد با کارت اصالت"),
            dict(title="سکه گرمی", slug="coin-gerami", kind="coin", ayar=900, sold_by_weight=False,
                 fixed_weight=Decimal("1.01"), wage_percent=Decimal("4"), stock_qty=30, is_featured=True, sort=3,
                 short_description="مناسب هدیه"),
            dict(title="انگشتر طلای ظریف", slug="ring-classic", kind="jewelry", ayar=750, sold_by_weight=False,
                 fixed_weight=Decimal("2.35"), wage_percent=Decimal("12"), stock_qty=5, is_featured=True, sort=4,
                 short_description="طرح کلاسیک، ۱۸ عیار"),
        ]
        for p in products:
            if not opts["demo_prices"]:  # در محیط واقعی موجودی را مدیر وارد می‌کند
                p.update(stock_weight=Decimal(0), stock_qty=0)
            Product.objects.get_or_create(slug=p["slug"], defaults=p)

        for i, (q, kw, a) in enumerate(FAQS):
            FAQ.objects.get_or_create(question=q, defaults={"keywords": kw, "answer": a, "sort": i})

        cat, _ = Category.objects.get_or_create(slug="guide", defaults={"title": "راهنمای خرید"})
        Post.objects.get_or_create(slug="melted-gold-guide", defaults=dict(
            title="راهنمای خرید طلای آب‌شده برای اولین بار", category=cat, status="published",
            excerpt="هر آنچه پیش از اولین خرید طلای آب‌شده باید بدانید: عیار، مظنه، فاکتور و تحویل.",
            body="<h2>طلای آب‌شده چیست؟</h2><p>طلای آب‌شده یا ذوب‌شده، طلایی است که به‌شکل قطعه‌های استاندارد "
                 "عرضه می‌شود و چون اجرت ساخت ندارد، برای پس‌انداز گزینه مناسبی است.</p>"
                 "<h2>عیار و مظنه</h2><p>قیمت طلای آب‌شده معمولاً بر اساس «مظنه» یعنی قیمت یک مثقال طلای ۱۷ عیار "
                 "اعلام می‌شود. ماشین‌حساب سایت این تبدیل‌ها را برایتان انجام می‌دهد.</p>"
                 "<h2>چرا فاکتور رسمی مهم است؟</h2><p>فاکتور رسمی با شماره سریال و QR، ضامن وزن و عیار طلای شماست.</p>"))
        self.stdout.write(self.style.SUCCESS("داده‌های اولیه ایجاد شد."))

    def _demo_prices(self, items):
        now = timezone.now()
        for sym, (item, demo) in items.items():
            if item.snapshots.exists():
                continue
            price = Decimal(demo)
            snaps = []
            for h in range(24 * 14, 0, -1):
                price = price * Decimal(1 + random.uniform(-0.004, 0.0045))
                snaps.append(PriceSnapshot(item=item, price=price.quantize(Decimal("1")), source="demo"))
            created = PriceSnapshot.objects.bulk_create(snaps)
            for i, s in enumerate(created):
                PriceSnapshot.objects.filter(pk=s.pk).update(created_at=now - timedelta(hours=len(created) - i))
            item.prev_close = created[-25].price
            item.last_price = created[-1].price
            item.last_source, item.last_updated = "demo", now
            item.save()
        self.stdout.write("قیمت‌های آزمایشی ثبت شد (فقط برای توسعه).")
