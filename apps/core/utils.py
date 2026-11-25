"""ابزارهای عمومی: اعداد فارسی، قالب‌بندی مبلغ، آی‌پی کاربر، محدودسازی نرخ درخواست."""
import hashlib
import hmac
import re
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.cache import cache

FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_LATIN = str.maketrans(FA_DIGITS + AR_DIGITS, "0123456789" * 2)
_TO_FA = str.maketrans("0123456789", FA_DIGITS)


def to_latin_digits(value) -> str:
    return str(value or "").translate(_TO_LATIN)


def to_fa_digits(value) -> str:
    return str(value).translate(_TO_FA)


def normalize_fa(text: str) -> str:
    """یکسان‌سازی حروف عربی/فارسی، حذف اعراب و نیم‌فاصله اضافه."""
    text = to_latin_digits(text or "")
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("ۀ", "ه")
    text = re.sub(r"[ً-ْٰ]", "", text)  # اعراب
    text = text.replace("‌", " ")
    return re.sub(r"\s+", " ", text).strip().lower()


def normalize_mobile(value: str) -> str:
    """تبدیل +98912..., 98912..., 912... به 0912..."""
    v = re.sub(r"\D", "", to_latin_digits(value))
    if v.startswith("0098"):
        v = v[4:]
    elif v.startswith("98") and len(v) == 12:
        v = v[2:]
    if len(v) == 10 and v.startswith("9"):
        v = "0" + v
    return v


MOBILE_RE = re.compile(r"^09\d{9}$")


def is_valid_mobile(value: str) -> bool:
    return bool(MOBILE_RE.match(value or ""))


def is_valid_national_code(code: str) -> bool:
    """اعتبارسنجی کد ملی ایران با رقم کنترل."""
    code = to_latin_digits(code).strip()
    if not re.fullmatch(r"\d{10}", code) or len(set(code)) == 1:
        return False
    check = int(code[9])
    s = sum(int(code[i]) * (10 - i) for i in range(9)) % 11
    return (s < 2 and check == s) or (s >= 2 and check == 11 - s)


def mask_mobile(m: str) -> str:
    return f"{m[:4]}***{m[-4:]}" if m and len(m) >= 8 else "***"


def mask_national_code(c: str) -> str:
    return f"{c[:3]}****{c[-3:]}" if c and len(c) == 10 else "***"


def keyed_hash(value: str) -> str:
    """هش HMAC برای جستجوی امن داده حساس بدون ذخیره مقدار خام."""
    return hmac.new(settings.HASH_PEPPER.encode(), value.encode(), hashlib.sha256).hexdigest()


def rial_to_toman(rial) -> int:
    return int(Decimal(rial or 0) / 10)


def round_rial(value) -> int:
    """گرد کردن به نزدیک‌ترین ریال."""
    return int(Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_number(n, fa=True) -> str:
    s = f"{int(n):,}".replace(",", "٬")
    return to_fa_digits(s) if fa else s


def get_client_ip(request) -> str:
    """آی‌پی واقعی کاربر. فقط به هدر X-Real-IP که Nginx خودمان می‌گذارد اعتماد می‌کنیم."""
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR", "")


def rate_limited(key: str, limit: int, window_seconds: int) -> bool:
    """True یعنی محدودیت رد شده است (درخواست باید رد شود)."""
    cache_key = f"rl:{key}"
    added = cache.add(cache_key, 1, window_seconds)
    if added:
        return False
    try:
        count = cache.incr(cache_key)
    except ValueError:
        cache.set(cache_key, 1, window_seconds)
        return False
    return count > limit


_ONES = ["", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"]
_TENS = ["", "ده", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"]
_TEENS = ["ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"]
_HUNDREDS = ["", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"]
_SCALES = ["", "هزار", "میلیون", "میلیارد", "هزار میلیارد"]


def _three_digits(n: int) -> str:
    parts = []
    h, rest = divmod(n, 100)
    if h:
        parts.append(_HUNDREDS[h])
    if 10 <= rest < 20:
        parts.append(_TEENS[rest - 10])
    else:
        t, o = divmod(rest, 10)
        if t:
            parts.append(_TENS[t])
        if o:
            parts.append(_ONES[o])
    return " و ".join(parts)


def number_to_words(n: int) -> str:
    """تبدیل عدد به حروف فارسی (برای فاکتور)."""
    n = int(n)
    if n == 0:
        return "صفر"
    if n < 0:
        return "منفی " + number_to_words(-n)
    groups = []
    i = 0
    while n > 0 and i < len(_SCALES):
        n, g = divmod(n, 1000)
        if g:
            word = _three_digits(g)
            groups.append(f"{word} {_SCALES[i]}".strip())
        i += 1
    return " و ".join(reversed(groups))
