import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from apps.core.models import TimeStamped
from apps.core.validators import validate_image


class Product(TimeStamped):
    class Kind(models.TextChoices):
        MELTED = "melted", "طلای آب‌شده"
        BAR = "bar", "شمش"
        COIN = "coin", "سکه"
        JEWELRY = "jewelry", "زیورآلات"

    title = models.CharField("عنوان", max_length=150)
    slug = models.SlugField("نامک (آدرس)", max_length=160, unique=True, allow_unicode=True)
    kind = models.CharField("نوع", max_length=10, choices=Kind.choices, default=Kind.MELTED)
    ayar = models.PositiveSmallIntegerField("عیار (در هزار)", default=750,
                                            help_text="۷۵۰ = ۱۸ عیار، ۹۰۰ = سکه، ۹۹۵ = شمش")
    assay_code = models.CharField("کد انگ (شماره ری‌گیری)", max_length=64, blank=True,
                                  help_text="کد حک‌شده روی همین قطعه یا محموله، با حفظ صفرهای ابتدا")
    assay_lab = models.CharField("آزمایشگاه ری‌گیری", max_length=160, blank=True)
    assay_fineness = models.DecimalField(
        "عیار آزمایشگاهی (در هزار)", max_digits=7, decimal_places=3, blank=True, null=True,
        validators=[MinValueValidator(Decimal("0.001")), MaxValueValidator(Decimal("1000"))],
        help_text="مقدار دقیق گزارش ری‌گیری. عیار مبنای قیمت در فیلد «عیار (در هزار)» تعیین می‌شود.")
    sold_by_weight = models.BooleanField(
        "فروش بر اساس وزن دلخواه", default=True,
        help_text="برای طلای آب‌شده فعال؛ برای کالای با وزن ثابت (انگشتر، سکه) غیرفعال کنید.")
    fixed_weight = models.DecimalField("وزن ثابت هر عدد (گرم)", max_digits=10, decimal_places=3,
                                       null=True, blank=True)
    min_weight = models.DecimalField("حداقل وزن سفارش (گرم)", max_digits=10, decimal_places=3, default=Decimal("0.5"))
    max_weight = models.DecimalField("حداکثر وزن هر سفارش (گرم)", max_digits=10, decimal_places=3, default=Decimal("50"))
    weight_step = models.DecimalField("گام وزن (گرم)", max_digits=6, decimal_places=3, default=Decimal("0.1"))

    wage_percent = models.DecimalField("اجرت ساخت (٪)", max_digits=5, decimal_places=2, default=0,
                                       validators=[MinValueValidator(0)])
    commission_percent = models.DecimalField("حق‌العمل (٪)", max_digits=5, decimal_places=2, default=0,
                                             validators=[MinValueValidator(0)])
    profit_percent = models.DecimalField("سود فروشنده (٪)", max_digits=5, decimal_places=2, null=True, blank=True,
                                         help_text="خالی = مقدار پیش‌فرض تنظیمات سایت")

    stock_weight = models.DecimalField("موجودی قابل فروش (گرم)", max_digits=12, decimal_places=3, default=0,
                                       help_text="فروش بیش از موجودی فیزیکی ممکن نیست.")
    stock_qty = models.PositiveIntegerField("موجودی (عدد) — کالای وزن ثابت", default=0)

    short_description = models.CharField("توضیح کوتاه", max_length=250, blank=True)
    description = models.TextField("توضیحات", blank=True)
    image = models.ImageField("تصویر اصلی", upload_to="products/%Y/%m/", blank=True, validators=[validate_image])
    is_active = models.BooleanField("فعال", default=True)
    is_featured = models.BooleanField("ویژه (صفحه اصلی)", default=False)
    sort = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ["sort", "-created_at"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        entered = (bool(self.assay_code), bool(self.assay_lab), self.assay_fineness is not None)
        if any(entered) and self.kind != self.Kind.MELTED:
            raise ValidationError({"kind": "شناسنامه ری‌گیری ویژه طلای آب‌شده است."})
        if any(entered) and not all(entered):
            raise ValidationError("کد انگ، نام آزمایشگاه و عیار آزمایشگاهی را با هم وارد کنید.")

    @property
    def assay_passport(self):
        if self.kind == self.Kind.MELTED:
            return {
                "code": self.assay_code,
                "lab": self.assay_lab,
                "fineness": str(self.assay_fineness) if self.assay_fineness is not None else None,
            }
        return None

    def get_absolute_url(self):
        return reverse("shop:product", args=[self.slug])

    @property
    def karat(self):
        return round(self.ayar * 24 / 1000, 1)

    @property
    def in_stock(self):
        return self.stock_weight > 0 if self.sold_by_weight else self.stock_qty > 0

    @property
    def placeholder(self):
        return {"melted": "img/products/melted.svg", "bar": "img/products/bar.svg",
                "coin": "img/products/coin.svg", "jewelry": "img/products/ring.svg"}[self.kind]


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("تصویر", upload_to="products/%Y/%m/", validators=[validate_image])
    alt = models.CharField("متن جایگزین", max_length=150, blank=True)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort"]
        verbose_name = "تصویر محصول"
        verbose_name_plural = "گالری تصاویر"


def _order_code():
    return "NK" + "".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(8))


class Order(TimeStamped):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        PAID = "paid", "پرداخت‌شده — در حال آماده‌سازی"
        READY = "ready", "آماده تحویل"
        DELIVERED = "delivered", "تحویل شد"
        CANCELLED = "cancelled", "لغو شده"
        EXPIRED = "expired", "منقضی (پرداخت نشد)"
        REFUNDED = "refunded", "بازگشت وجه"

    code = models.CharField("کد سفارش", max_length=12, unique=True, default=_order_code, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders",
                             verbose_name="مشتری")
    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.PENDING,
                              db_index=True)

    # قیمت قفل‌شده در لحظه ثبت
    gram18_price = models.BigIntegerField("نرخ هر گرم ۱۸ عیار (ریال)")
    price_source = models.CharField("منبع قیمت", max_length=60)
    price_time = models.DateTimeField("زمان قیمت")
    vat_percent = models.DecimalField("نرخ مالیات", max_digits=5, decimal_places=2)

    gold_value = models.BigIntegerField("ارزش طلا", default=0)
    wage = models.BigIntegerField("اجرت", default=0)
    commission = models.BigIntegerField("حق‌العمل", default=0)
    profit = models.BigIntegerField("سود", default=0)
    vat = models.BigIntegerField("مالیات بر ارزش افزوده", default=0)
    total = models.BigIntegerField("مبلغ کل (ریال)", default=0)

    expires_at = models.DateTimeField("مهلت پرداخت")
    paid_at = models.DateTimeField("زمان پرداخت", null=True, blank=True)
    delivered_at = models.DateTimeField("زمان تحویل", null=True, blank=True)
    delivered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+", verbose_name="تحویل‌دهنده")
    customer_note = models.CharField("توضیح مشتری", max_length=300, blank=True)
    staff_note = models.TextField("یادداشت داخلی", blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"]), models.Index(fields=["status", "expires_at"])]

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return reverse("shop:order_detail", args=[self.code])

    @property
    def total_weight(self):
        return sum((i.weight * i.quantity for i in self.items.all()), Decimal(0))

    @property
    def is_payable(self):
        from django.utils import timezone

        return self.status == self.Status.PENDING and self.expires_at > timezone.now()

    @property
    def steps(self):
        order = ["pending", "paid", "ready", "delivered"]
        idx = order.index(self.status) if self.status in order else -1
        labels = ["ثبت سفارش", "پرداخت", "آماده تحویل", "تحویل"]
        return [{"label": lbl, "done": i <= idx} for i, lbl in enumerate(labels)]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name="محصول")
    title = models.CharField("شرح", max_length=150)
    ayar = models.PositiveSmallIntegerField("عیار")
    assay_passport = models.JSONField("شناسنامه ری‌گیری هنگام سفارش", blank=True, null=True, editable=False)
    weight = models.DecimalField("وزن هر واحد (گرم)", max_digits=10, decimal_places=3)
    quantity = models.PositiveIntegerField("تعداد", default=1)
    gram_price = models.BigIntegerField("قیمت هر گرم (همان عیار)")
    wage_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    profit_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    gold_value = models.BigIntegerField(default=0)
    wage = models.BigIntegerField(default=0)
    commission = models.BigIntegerField(default=0)
    profit = models.BigIntegerField(default=0)
    vat = models.BigIntegerField(default=0)
    total = models.BigIntegerField(default=0)

    class Meta:
        verbose_name = "قلم سفارش"
        verbose_name_plural = "اقلام سفارش"

    def __str__(self):
        return f"{self.title} × {self.quantity}"
