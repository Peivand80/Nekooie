"""
فرمول‌های محاسبه قیمت طلا — همین فرمول‌ها در static/js/calculator.js هم پیاده شده‌اند
(تست‌ها برابری را تضمین می‌کنند).

قیمت نهایی (روش متداول بازار ایران):
    ارزش طلا   = وزن × قیمت هر گرم (همان عیار)
    اجرت       = ارزش طلا × درصد اجرت
    حق‌العمل    = ارزش طلا × درصد حق‌العمل   (برای طلای آب‌شده به‌جای اجرت)
    سود        = (ارزش طلا + اجرت + حق‌العمل) × درصد سود
    مالیات     = (اجرت + حق‌العمل + سود) × نرخ ارزش افزوده      ← اصل طلا معاف است
    جمع        = ارزش طلا + اجرت + حق‌العمل + سود + مالیات
"""
from dataclasses import asdict, dataclass
from decimal import ROUND_DOWN, Decimal

from apps.core.utils import round_rial

D = Decimal
GRAMS_PER_MESGHAL = D("4.6083")        # یک مثقال = ۴٫۶۰۸۳ گرم
MESGHAL_TO_GRAM18 = D("4.3318")        # قیمت گرم ۱۸ = مظنه مثقال (۷۰۵) ÷ ۴٫۳۳۱۸
GRAMS_PER_TROY_OUNCE = D("31.1034768")
GRAMS_PER_NOKHOD = GRAMS_PER_MESGHAL / 24
SOOT_PER_GRAM = D("1000")              # هر گرم = ۱۰۰۰ سوت
BASE_AYAR = 750

UNITS = {  # بر حسب گرم
    "gram": D(1),
    "mesghal": GRAMS_PER_MESGHAL,
    "soot": D(1) / SOOT_PER_GRAM,
    "nokhod": GRAMS_PER_NOKHOD,
    "ounce": GRAMS_PER_TROY_OUNCE,
    "kilogram": D(1000),
}


def convert_weight(value, from_unit: str, to_unit: str) -> Decimal:
    grams = D(str(value)) * UNITS[from_unit]
    return grams / UNITS[to_unit]


def convert_ayar_weight(weight, from_ayar: int, to_ayar: int) -> Decimal:
    """وزن معادل طلای خالص بین دو عیار (مثلاً ۱۰ گرم ۲۴ عیار = ؟ گرم ۱۸ عیار)."""
    return D(str(weight)) * D(from_ayar) / D(to_ayar)


def gram_price_for_ayar(gram18_price, ayar: int) -> Decimal:
    return D(str(gram18_price)) * D(ayar) / D(BASE_AYAR)


def gram18_from_mesghal(mesghal_price) -> Decimal:
    return D(str(mesghal_price)) / MESGHAL_TO_GRAM18


def gram18_from_ounce(ounce_usd, usd_rial) -> Decimal:
    """قیمت تئوریک (جهانی) گرم ۱۸ عیار از روی انس و دلار."""
    return D(str(ounce_usd)) * D(str(usd_rial)) / GRAMS_PER_TROY_OUNCE * D("0.75")


@dataclass
class Breakdown:
    weight: Decimal
    ayar: int
    gram_price: int
    gold_value: int
    wage: int
    commission: int
    profit: int
    vat: int
    total: int

    def as_dict(self):
        d = asdict(self)
        d["weight"] = str(self.weight)
        return d


def _pct(x) -> Decimal:
    return D(str(x or 0)) / D(100)


def price_breakdown(weight, gram18_price, ayar=750, wage_pct=0, commission_pct=0,
                    profit_pct=0, vat_pct=10) -> Breakdown:
    weight = D(str(weight))
    gp = gram_price_for_ayar(gram18_price, ayar)
    gold = weight * gp
    wage = gold * _pct(wage_pct)
    comm = gold * _pct(commission_pct)
    profit = (gold + wage + comm) * _pct(profit_pct)
    vat = (wage + comm + profit) * _pct(vat_pct)
    parts = [round_rial(x) for x in (gold, wage, comm, profit, vat)]
    return Breakdown(weight, int(ayar), round_rial(gp), *parts, total=sum(parts))


def weight_for_budget(budget, gram18_price, ayar=750, wage_pct=0, commission_pct=0,
                      profit_pct=0, vat_pct=10, step=D("0.001")) -> Decimal:
    """با این مبلغ (ریال) چند گرم طلا می‌شود خرید؟ (رو به پایین تا مضرب step)"""
    gp = gram_price_for_ayar(gram18_price, ayar)
    w, c, p, v = _pct(wage_pct), _pct(commission_pct), _pct(profit_pct), _pct(vat_pct)
    k = 1 + w + c + (1 + w + c) * p
    factor = k + v * (k - 1)  # مالیات روی هرچه غیر از اصل طلا
    if gp <= 0:
        return D(0)
    raw = D(str(budget)) / (gp * factor)
    return (raw / step).to_integral_value(rounding=ROUND_DOWN) * step
