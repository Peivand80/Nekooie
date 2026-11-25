from django.conf import settings
from django.db import models


class PriceItem(models.Model):
    """یک نماد قیمتی مثل «طلای ۱۸ عیار (گرم)»، «مثقال آب‌شده»، «سکه امامی»، «انس جهانی»."""

    class Category(models.TextChoices):
        GOLD = "gold", "طلا"
        COIN = "coin", "سکه"
        GLOBAL = "global", "بازار جهانی"
        CURRENCY = "currency", "ارز"

    class Unit(models.TextChoices):
        RIAL = "rial", "ریال"
        USD = "usd", "دلار"

    symbol = models.SlugField("نماد", max_length=40, unique=True,
                              help_text="مثال: gold18, mesghal, coin_emami, ounce, usd")
    title = models.CharField("عنوان", max_length=80)
    category = models.CharField("دسته", max_length=10, choices=Category.choices, default=Category.GOLD)
    unit = models.CharField("واحد", max_length=5, choices=Unit.choices, default=Unit.RIAL)
    ayar = models.PositiveSmallIntegerField("عیار (در هزار)", null=True, blank=True,
                                            help_text="برای طلا: ۷۵۰ = ۱۸ عیار")
    sort = models.PositiveSmallIntegerField("ترتیب", default=0)
    show_in_ticker = models.BooleanField("نمایش در نوار قیمت", default=True)
    is_active = models.BooleanField("فعال", default=True)
    max_jump_percent = models.DecimalField(
        "حداکثر جهش مجاز در هر به‌روزرسانی (٪)", max_digits=5, decimal_places=2, default=8,
        help_text="اگر قیمت دریافتی بیش از این تغییر کند، رد و هشدار ثبت می‌شود (محافظت در برابر داده خراب).")

    # آخرین مقدار (برای سرعت؛ تاریخچه در PriceSnapshot)
    last_price = models.DecimalField("آخرین قیمت", max_digits=20, decimal_places=2, null=True, blank=True)
    prev_close = models.DecimalField("قیمت روز قبل", max_digits=20, decimal_places=2, null=True, blank=True)
    last_source = models.CharField("منبع", max_length=60, blank=True)
    last_updated = models.DateTimeField("آخرین به‌روزرسانی", null=True, blank=True)

    class Meta:
        verbose_name = "نماد قیمت"
        verbose_name_plural = "نمادهای قیمت"
        ordering = ["sort", "id"]

    def __str__(self):
        return self.title

    @property
    def change_percent(self):
        if self.last_price and self.prev_close:
            return round(float((self.last_price - self.prev_close) / self.prev_close * 100), 2)
        return 0.0


class PriceSnapshot(models.Model):
    item = models.ForeignKey(PriceItem, on_delete=models.CASCADE, related_name="snapshots")
    price = models.DecimalField(max_digits=20, decimal_places=2)
    source = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        verbose_name = "ثبت قیمت"
        verbose_name_plural = "تاریخچه قیمت‌ها"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["item", "-created_at"])]

    def __str__(self):
        return f"{self.item.symbol}: {self.price}"


class PriceFeed(models.Model):
    """
    منبع خودکار قیمت (وب‌سرویس JSON). می‌توانید وب‌سرویس اتحادیه، یا سرویس‌های تجاری قیمت را تعریف کنید.
    نگاشت (mapping) مشخص می‌کند هر نماد از کجای JSON خوانده شود؛ مثال:
        {"gold18": "data.gold.18k.price", "mesghal": "data.gold.mesghal.price", "coin_emami": "data.coin.emami"}
    برای آرایه‌ها از ایندکس استفاده کنید: "items.3.value"
    یا جستجو در آرایه: "gold[symbol=IR_GOLD_18K].price"
    """

    name = models.CharField("نام منبع", max_length=60)
    url = models.URLField("آدرس وب‌سرویس")
    auth_header = models.CharField("نام هدر احراز (اختیاری)", max_length=60, blank=True,
                                   help_text="مثال: Authorization")
    auth_value = models.CharField("مقدار هدر (توکن)", max_length=300, blank=True,
                                  help_text="مثال: Bearer xxxx — در ادمین نمایش داده نمی‌شود.")
    mapping = models.JSONField("نگاشت نماد → مسیر JSON", default=dict)
    multiplier = models.DecimalField("ضریب تبدیل واحد", max_digits=8, decimal_places=4, default=10,
                                     help_text="اگر منبع تومان می‌دهد ۱۰ (تبدیل به ریال)؛ اگر ریال می‌دهد ۱.")
    priority = models.PositiveSmallIntegerField("اولویت (کمتر = مهم‌تر)", default=10)
    is_active = models.BooleanField("فعال", default=True)
    last_ok_at = models.DateTimeField("آخرین دریافت موفق", null=True, blank=True)
    last_error = models.TextField("آخرین خطا", blank=True)

    class Meta:
        verbose_name = "منبع قیمت خودکار"
        verbose_name_plural = "منابع قیمت خودکار"
        ordering = ["priority"]

    def __str__(self):
        return self.name


class ShopRate(models.Model):
    """
    نرخ معاملاتی فروشگاه برای هر عیار. قیمت مرجع از یک نماد (مثلاً gold18) گرفته می‌شود
    و با حاشیه فروش/خرید تنظیم می‌شود؛ یا مدیر به‌صورت دستی نرخ را تعیین می‌کند.
    """

    title = models.CharField("عنوان", max_length=60, default="طلای آب‌شده ۱۸ عیار")
    base_item = models.ForeignKey(PriceItem, on_delete=models.PROTECT, verbose_name="نماد مرجع (هر گرم)")
    sell_markup_percent = models.DecimalField("اختلاف نرخ فروش به مشتری (٪)", max_digits=5,
                                              decimal_places=2, default=0)
    use_manual = models.BooleanField("استفاده از نرخ دستی", default=False)
    manual_price = models.DecimalField("نرخ دستی هر گرم (ریال)", max_digits=20, decimal_places=0,
                                       null=True, blank=True)
    manual_set_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "نرخ معاملاتی فروشگاه"
        verbose_name_plural = "نرخ‌های معاملاتی فروشگاه"

    def __str__(self):
        return self.title
