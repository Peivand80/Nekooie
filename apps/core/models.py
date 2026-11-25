from django.conf import settings
from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


from .validators import validate_image


class TimeStamped(models.Model):
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("به‌روزرسانی", auto_now=True)

    class Meta:
        abstract = True


class SiteSettings(models.Model):
    """تنظیمات کسب‌وکار که از پنل ادمین قابل تغییر است (تک‌رکوردی)."""

    shop_name = models.CharField("نام فروشگاه", max_length=100, default="طلای نکویی")
    slogan = models.CharField("شعار", max_length=200, default="طلای آب‌شده و زیورآلات با فاکتور رسمی")
    phone = models.CharField("تلفن", max_length=30, blank=True, default="")
    mobile = models.CharField("موبایل پشتیبانی", max_length=20, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    address = models.TextField("نشانی", default="کرمان، خیابان امام")
    postal_code = models.CharField("کدپستی", max_length=10, blank=True)
    working_hours = models.CharField("ساعات کاری (متنی)", max_length=200,
                                     default="شنبه تا چهارشنبه ۱۰ تا ۱۹ — پنجشنبه ۱۰ تا ۱۴")
    instagram = models.CharField("اینستاگرام", max_length=100, blank=True)
    telegram = models.CharField("تلگرام/بله/ایتا", max_length=100, blank=True)

    # اطلاعات قانونی (روی فاکتور درج می‌شود)
    legal_name = models.CharField("نام حقیقی/حقوقی فروشنده", max_length=150, default="—")
    license_image = models.ImageField("تصویر عمومی پروانه کسب", upload_to="credentials/%Y/", blank=True,
                                     validators=[validate_image], help_text="تصویر مناسب انتشار عمومی را بارگذاری کنید.")
    packing_details = models.TextField("رویه واقعی بسته‌بندی شعبه", blank=True)
    economic_code = models.CharField("کد اقتصادی / شناسه ملی", max_length=20, blank=True)
    business_license_no = models.CharField("شماره پروانه کسب", max_length=50, blank=True)
    union_member_no = models.CharField("شماره عضویت اتحادیه", max_length=50, blank=True)
    enamad_html = models.TextField("کد اینماد (HTML ارائه‌شده توسط enamad.ir)", blank=True,
                                   help_text="فقط کدی که سایت اینماد می‌دهد را اینجا بچسبانید.")

    # پارامترهای قیمت‌گذاری
    vat_percent = models.DecimalField("نرخ مالیات بر ارزش افزوده (٪)", max_digits=5, decimal_places=2,
                                      default=10, validators=[MinValueValidator(0), MaxValueValidator(30)],
                                      help_text="فقط بر اجرت، حق‌العمل و سود اعمال می‌شود؛ اصل طلا معاف است.")
    default_profit_percent = models.DecimalField("سود پیش‌فرض فروشنده (٪)", max_digits=5, decimal_places=2,
                                                 default=7)
    price_lock_seconds = models.PositiveIntegerField("مدت قفل قیمت پیش‌فاکتور (ثانیه)", default=300)
    price_stale_minutes = models.PositiveIntegerField(
        "حداکثر عمر قیمت معتبر (دقیقه)", default=15,
        help_text="اگر آخرین قیمت قدیمی‌تر باشد، ثبت سفارش موقتاً متوقف می‌شود.")
    ordering_enabled = models.BooleanField("ثبت سفارش فعال است", default=True)
    ordering_disabled_message = models.CharField("پیام توقف سفارش", max_length=200, blank=True,
                                                 default="به‌دلیل نوسان شدید بازار، ثبت سفارش موقتاً متوقف است.")
    max_daily_grams_per_user = models.DecimalField("سقف خرید روزانه هر کاربر (گرم)", max_digits=8,
                                                   decimal_places=3, default=100)
    max_delivery_days = models.PositiveSmallIntegerField(
        "حداکثر فاصله تحویل (روز)", default=7,
        help_text="طبق دستورالعمل خرید و فروش برخط طلا، تحویل فیزیکی حداکثر ظرف ۷ روز.")
    min_prepare_minutes = models.PositiveIntegerField("حداقل زمان آماده‌سازی سفارش (دقیقه)", default=120)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"

    def __str__(self):
        return "تنظیمات سایت"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete("site_settings")

    def delete(self, *args, **kwargs):  # تک‌رکوردی است
        return None

    @classmethod
    def load(cls):
        obj = cache.get("site_settings")
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set("site_settings", obj, 300)
        return obj


class Branch(TimeStamped):
    name = models.CharField("نام شعبه", max_length=100)
    address = models.TextField("نشانی")
    phone = models.CharField("تلفن", max_length=30, blank=True)
    latitude = models.DecimalField("عرض جغرافیایی", max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField("طول جغرافیایی", max_digits=9, decimal_places=6, null=True, blank=True)
    map_link = models.URLField("لینک نقشه (نشان/بلد/گوگل)", blank=True)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "شعبه"
        verbose_name_plural = "شعبه‌ها"

    @property
    def directions_url(self):
        if self.map_link:
            return self.map_link
        if self.latitude is not None and self.longitude is not None:
            return f"https://www.google.com/maps/dir/?api=1&destination={self.latitude},{self.longitude}"
        return ""

    def __str__(self):
        return self.name


class BranchPhoto(models.Model):
    branch = models.ForeignKey(Branch, related_name="photos", on_delete=models.CASCADE, verbose_name="شعبه")
    image = models.ImageField("عکس واقعی شعبه", upload_to="branches/%Y/", validators=[validate_image])
    caption = models.CharField("شرح تصویر", max_length=160)
    position = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "تصویر شعبه"
        verbose_name_plural = "تصاویر شعبه"

    def __str__(self):
        return self.caption


class AuditLog(models.Model):
    """ثبت رویدادهای حساس امنیتی/مالی (غیرقابل ویرایش از ادمین)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             verbose_name="کاربر")
    action = models.CharField("رویداد", max_length=60, db_index=True)
    ip = models.GenericIPAddressField("آی‌پی", null=True, blank=True)
    meta = models.JSONField("جزئیات", default=dict, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "رویداد امنیتی"
        verbose_name_plural = "گزارش رویدادها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} @ {self.created_at:%Y-%m-%d %H:%M}"

    @classmethod
    def log(cls, action, request=None, user=None, **meta):
        from .utils import get_client_ip

        ip = get_client_ip(request) if request else None
        if user is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
            user = request.user
        return cls.objects.create(action=action, user=user, ip=ip or None, meta=meta)


class ContactMessage(TimeStamped):
    name = models.CharField("نام", max_length=100)
    mobile = models.CharField("موبایل", max_length=11)
    subject = models.CharField("موضوع", max_length=150)
    message = models.TextField("پیام", max_length=3000)
    is_handled = models.BooleanField("رسیدگی شد", default=False)

    class Meta:
        verbose_name = "پیام تماس"
        verbose_name_plural = "پیام‌های تماس"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} - {self.subject}"
