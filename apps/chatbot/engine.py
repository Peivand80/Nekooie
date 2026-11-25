"""
موتور چت‌بات «طلایار».
پاسخ‌ها ابتدا با قواعد داخلی و داده‌های زنده (قیمت، سفارش، ساعات کاری) و پرسش‌های متداول ساخته می‌شوند.
اگر CHATBOT_LLM_URL تنظیم شده باشد، پرسش‌های بی‌پاسخ به یک مدل زبانی (سازگار با OpenAI API)
ارسال می‌شود — بدون ارسال هیچ اطلاعات هویتی کاربر.
"""
import logging
import re
from decimal import Decimal

import requests
from django.conf import settings
from django.urls import reverse

from apps.core.models import Branch, SiteSettings
from apps.core.utils import format_number, normalize_fa, to_fa_digits
from apps.pricing.calculator import convert_weight, price_breakdown, weight_for_budget
from apps.pricing.models import PriceItem
from apps.pricing.services import PriceUnavailable, shop_gram18_price

from .models import FAQ

logger = logging.getLogger("nekooie")

DEFAULT_SUGGESTIONS = ["قیمت طلای ۱۸ عیار", "۵ گرم طلا چند می‌شود؟", "با ۲۰ میلیون چقدر طلا می‌شود؟",
                       "چطور خرید کنم؟", "ساعات کاری و آدرس", "وضعیت سفارش من"]

UNIT_WORDS = {"گرم": "gram", "مثقال": "mesghal", "سوت": "soot", "نخود": "nokhod", "انس": "ounce", "اونس": "ounce"}
MULTIPLIERS = {"هزار": 1_000, "میلیون": 1_000_000, "ملیون": 1_000_000, "میلیارد": 1_000_000_000}
PRICE_KEYWORDS = {
    "امامی": "coin_emami", "بهار": "coin_bahar", "نیم سکه": "coin_half", "ربع": "coin_quarter",
    "گرمی": "coin_gerami", "مثقال": "mesghal", "مظنه": "mesghal", "انس": "ounce", "اونس": "ounce",
    "دلار": "usd", "۲۴ عیار": "gold24", "24 عیار": "gold24", "18 عیار": "gold18", "۱۸ عیار": "gold18",
}


def toman(rial) -> str:
    return format_number(int(Decimal(rial) / 10)) + " تومان"


def _num(s: str) -> Decimal:
    return Decimal(s.replace("/", ".").replace("٫", "."))


class Reply(dict):
    def __init__(self, text, intent, suggestions=None, link=None, link_text=None):
        super().__init__(reply=text, intent=intent, suggestions=suggestions or [], link=link, link_text=link_text)


def _shop_price():
    try:
        return shop_gram18_price()[0]
    except PriceUnavailable:
        return None


def intent_greeting(t, user):
    if re.search(r"^(سلام|درود|وقت بخیر|صبح بخیر|عصر بخیر|hi|hello)\b", t):
        name = f" {user.first_name}" if user and user.is_authenticated and user.first_name else ""
        return Reply(f"سلام{name}! من «طلایار» هستم، دستیار هوشمند طلای نکویی 🌟\n"
                     "می‌توانم قیمت لحظه‌ای را بگویم، برایتان حساب‌وکتاب کنم یا مراحل خرید را توضیح دهم.",
                     "greeting", DEFAULT_SUGGESTIONS[:4])


def intent_budget(t, user):
    m = re.search(r"(?:با\s*)?(\d+(?:[./٫]\d+)?)\s*(هزار|میلیون|ملیون|میلیارد)?\s*(تومان|تومن|ریال)", t)
    if not m or not re.search(r"چقدر|چند|چه مقدار|چند گرم|میشه|می شه|میتوان|می توان", t):
        return None
    amount = _num(m.group(1)) * MULTIPLIERS.get(m.group(2) or "", 1)
    rial = amount if m.group(3) == "ریال" else amount * 10
    p = _shop_price()
    if not p:
        return Reply("قیمت لحظه‌ای فعلاً در دسترس نیست؛ چند دقیقه دیگر دوباره بپرسید.", "budget")
    s = SiteSettings.load()
    w = weight_for_budget(rial, p, 750, 0, 0, s.default_profit_percent, s.vat_percent, step=Decimal("0.01"))
    return Reply(f"با {toman(rial)} حدوداً {to_fa_digits(w.normalize())} گرم طلای آب‌شده ۱۸ عیار "
                 f"(با احتساب سود و مالیات) می‌توانید بخرید.\nنرخ هر گرم فعلاً {toman(p)} است.",
                 "budget", ["قیمت طلای ۱۸ عیار", "چطور خرید کنم؟"], reverse("pricing:calculator"),
                 "محاسبه دقیق در ماشین‌حساب")


def intent_weight_price(t, user):
    m = re.search(r"(\d+(?:[./٫]\d+)?)\s*(گرم|مثقال|سوت|نخود|انس|اونس)", t)
    if not m or not re.search(r"چند|قیمت|چقدر|ارزش|میشه|می شه|حساب", t):
        return None
    qty, unit = _num(m.group(1)), UNIT_WORDS[m.group(2)]
    grams = convert_weight(qty, unit, "gram")
    ayar_m = re.search(r"(\d{2})\s*عیار", t)
    ayar = {24: 999, 22: 916, 21: 875, 18: 750, 17: 705}.get(int(ayar_m.group(1)), 750) if ayar_m else 750
    p = _shop_price()
    if not p:
        return Reply("قیمت لحظه‌ای فعلاً در دسترس نیست؛ چند دقیقه دیگر دوباره بپرسید.", "weight_price")
    s = SiteSettings.load()
    b = price_breakdown(grams, p, ayar, 0, 0, s.default_profit_percent, s.vat_percent)
    karat = round(ayar * 24 / 1000)
    extra = "" if unit == "gram" else f" (معادل {to_fa_digits(round(grams, 3))} گرم)"
    text = (f"{to_fa_digits(qty.normalize())} {m.group(2)} طلای {to_fa_digits(karat)} عیار{extra}:\n"
            f"• ارزش طلا: {toman(b.gold_value)}\n• سود فروشنده: {toman(b.profit)}\n"
            f"• مالیات: {toman(b.vat)}\n• جمع تقریبی: {toman(b.total)}")
    if "زیور" in t or "اجرت" in t or "انگشتر" in t or "گردنبند" in t:
        text += "\nبرای زیورآلات، اجرت ساخت هم اضافه می‌شود؛ در ماشین‌حساب درصد اجرت را وارد کنید."
    return Reply(text, "weight_price", ["با ۵۰ میلیون چقدر طلا می‌شود؟"], reverse("pricing:calculator"),
                 "ماشین‌حساب کامل")


def intent_price(t, user):
    if not re.search(r"قیمت|نرخ|چند است|چنده|امروز", t):
        return None
    symbol = next((sym for kw, sym in PRICE_KEYWORDS.items() if normalize_fa(kw) in t), None)
    if symbol is None and re.search(r"سکه", t):
        items = PriceItem.objects.filter(category="coin", is_active=True, last_price__isnull=False)
        if items:
            lines = "\n".join(f"• {i.title}: {toman(i.last_price)}" for i in items)
            return Reply(f"قیمت سکه‌ها:\n{lines}", "price", link=reverse("pricing:prices"), link_text="همه قیمت‌ها")
    symbol = symbol or "gold18"
    item = PriceItem.objects.filter(symbol=symbol, last_price__isnull=False).first()
    if not item:
        return Reply("این قیمت فعلاً ثبت نشده است.", "price", link=reverse("pricing:prices"),
                     link_text="جدول قیمت‌ها")
    val = (f"{format_number(item.last_price)} دلار" if item.unit == "usd" else toman(item.last_price))
    ch = item.change_percent
    trend = f" ({'▲' if ch > 0 else '▼' if ch < 0 else '■'} {to_fa_digits(abs(ch))}٪ نسبت به دیروز)" if ch else ""
    text = f"{item.title}: {val}{trend}"
    shop = _shop_price()
    if symbol == "gold18" and shop:
        text += f"\nنرخ خرید طلای آب‌شده از نکویی: هر گرم {toman(shop)}"
    return Reply(text, "price", ["۱۰ گرم طلا چند می‌شود؟", "قیمت سکه امامی"], reverse("pricing:prices"),
                 "نمودار و همه قیمت‌ها")


def intent_order_status(t, user):
    code = re.search(r"nk[a-z0-9]{8}", t)
    if not (code or re.search(r"سفارش|پیگیری|وضعیت", t)):
        return None
    if not (user and user.is_authenticated):
        return Reply("برای پیگیری سفارش ابتدا وارد حساب کاربری شوید.", "order_status",
                     link=reverse("accounts:login"), link_text="ورود / ثبت‌نام")
    from apps.shop.models import Order

    qs = Order.objects.filter(user=user)
    if code:
        qs = qs.filter(code__iexact=code.group(0))
    orders = list(qs[:3])
    if not orders:
        return Reply("سفارشی با این مشخصات در حساب شما پیدا نشد.", "order_status")
    lines = []
    for o in orders:
        a = getattr(o, "appointment", None)
        when = ""
        if a and a.status == "booked":
            from apps.core.templatetags.fa import jdate

            when = f" — نوبت تحویل: {jdate(a.start)}"
        lines.append(f"• {o.code}: {o.get_status_display()}{when}")
    return Reply("وضعیت سفارش‌های اخیر شما:\n" + "\n".join(lines), "order_status",
                 link=reverse("shop:my_orders"), link_text="جزئیات سفارش‌ها")


def intent_info(t, user):
    s = SiteSettings.load()
    if re.search(r"ساعت|باز|تعطیل|کی باز|آدرس|نشانی|کجا|شعبه|مسیر|لوکیشن|تلفن|شماره تماس", t):
        branches = "\n".join(f"📍 {b.name}: {b.address}" for b in Branch.objects.filter(is_active=True)[:3])
        return Reply(f"🕘 {s.working_hours}\n{branches or '📍 ' + s.address}\n☎️ {to_fa_digits(s.phone)}",
                     "info", link=reverse("core:contact"), link_text="نقشه و تماس")
    if re.search(r"خرید|سفارش بدم|چطور|چگونه|مراحل|روند", t):
        return Reply("خرید در ۴ گام:\n۱) ورود با شماره موبایل و کد پیامکی\n۲) تکمیل احراز هویت (کد ملی)\n"
                     "۳) انتخاب وزن طلا ← قفل قیمت برای چند دقیقه ← انتخاب زمان مراجعه پیشنهادی\n"
                     "۴) پرداخت از درگاه بانکی ← صدور فاکتور رسمی ← تحویل حضوری با کارت ملی",
                     "howto", ["مدارک لازم برای تحویل", "ساعات کاری و آدرس"], reverse("shop:products"),
                     "شروع خرید")
    if re.search(r"مدارک|کارت ملی|تحویل|وکالت|نماینده", t):
        return Reply(f"هنگام مراجعه، کارت ملی صاحب حساب و کد تحویل ۶ رقمی (در پنل و پیامک) را همراه داشته باشید. "
                     f"تحویل فقط به خود خریدار انجام می‌شود. طلای خریداری‌شده حداکثر ظرف "
                     f"{to_fa_digits(s.max_delivery_days)} روز باید تحویل گرفته شود.", "delivery")
    if re.search(r"احراز|ثبت ?نام|کد ملی|کد تایید|پیامک|اس ام اس", t):
        return Reply("ثبت‌نام فقط با شماره موبایل به نام خودتان انجام می‌شود. پس از ورود با کد پیامکی، "
                     "نام و کد ملی را وارد کنید؛ تطابق مالکیت سیم‌کارت با کد ملی استعلام می‌شود. "
                     "اگر کد پیامک نرسید، پس از ۹۰ ثانیه دوباره درخواست دهید.", "kyc",
                     link=reverse("accounts:login"), link_text="ورود / ثبت‌نام")
    if re.search(r"فاکتور|مالیات|ارزش افزوده|اجرت", t):
        return Reply(f"برای هر خرید فاکتور رسمی با شماره سریال و QR استعلام صادر می‌شود. در فاکتور ارزش طلا، "
                     f"اجرت، حق‌العمل، سود و مالیات بر ارزش افزوده ({to_fa_digits(s.vat_percent.normalize())}٪ "
                     f"فقط روی اجرت و سود — اصل طلا معاف است) جداگانه درج می‌شود.", "invoice")
    if re.search(r"درگاه|پرداخت|کارت|قسط|اقساط", t):
        return Reply("پرداخت فقط از طریق درگاه رسمی شاپرکی انجام می‌شود. ما هیچ‌وقت شماره کارت یا رمز شما را "
                     "در چت یا پیامک درخواست نمی‌کنیم.", "payment")
    return None


def intent_faq(t, user):
    best, best_score = None, 0.0
    words = set(t.split())
    for f in FAQ.objects.filter(is_active=True):
        kws = [normalize_fa(k) for k in f.keywords.split(",") if k.strip()]
        score = sum(2 for k in kws if k and k in t)
        qwords = set(normalize_fa(f.question).split())
        score += len(words & qwords) / max(len(qwords), 1)
        if score > best_score:
            best, best_score = f, score
    if best and best_score >= 1.5:
        return Reply(best.answer, "faq", link=best.link or None, link_text="بیشتر بخوانید" if best.link else None)
    return None


def intent_llm(raw, user):
    if not settings.CHATBOT_LLM_URL:
        return None
    s = SiteSettings.load()
    p = _shop_price()
    system = (f"تو «طلایار» دستیار فروشگاه طلای {s.shop_name} هستی. فقط درباره طلا، قیمت، خرید از این فروشگاه، "
              f"مراحل ثبت‌نام و تحویل پاسخ بده، کوتاه و فارسی. توصیه سرمایه‌گذاری قطعی نده. "
              f"اطلاعات: ساعات کاری {s.working_hours}؛ نشانی {s.address}؛ تلفن {s.phone}؛ "
              f"قیمت هر گرم ۱۸ عیار {toman(p) if p else 'نامشخص'}. هرگز اطلاعات کارت یا رمز درخواست نکن.")
    try:
        r = requests.post(settings.CHATBOT_LLM_URL, timeout=20,
                          headers={"Authorization": f"Bearer {settings.CHATBOT_LLM_KEY}"},
                          json={"model": settings.CHATBOT_LLM_MODEL, "max_tokens": 400, "temperature": 0.3,
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": raw[:500]}]})
        text = r.json()["choices"][0]["message"]["content"].strip()
        return Reply(text, "llm")
    except Exception as exc:  # noqa: BLE001
        logger.warning("chatbot llm error: %s", exc)
        return None


INTENTS = [intent_greeting, intent_budget, intent_weight_price, intent_price, intent_order_status, intent_info,
           intent_faq]


def answer(message: str, user=None) -> Reply:
    t = normalize_fa(message)[:500]
    if not t:
        return Reply("پیامتان خالی بود 🙂 چطور می‌توانم کمک کنم؟", "empty", DEFAULT_SUGGESTIONS)
    for fn in INTENTS:
        r = fn(t, user)
        if r:
            return r
    r = intent_llm(message, user)
    if r:
        return r
    s = SiteSettings.load()
    return Reply(f"متوجه پرسش شما نشدم 🙏 می‌توانید یکی از موارد زیر را انتخاب کنید یا با شماره "
                 f"{to_fa_digits(s.phone)} تماس بگیرید.", "fallback", DEFAULT_SUGGESTIONS)
