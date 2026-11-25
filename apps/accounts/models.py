from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.fields import EncryptedCharField
from apps.core.utils import is_valid_mobile, keyed_hash, mask_national_code, normalize_mobile


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, mobile, password=None, **extra):
        mobile = normalize_mobile(mobile)
        if not is_valid_mobile(mobile):
            raise ValueError("شماره موبایل نامعتبر است.")
        user = self.model(mobile=mobile, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # مشتری‌ها فقط با کد پیامکی وارد می‌شوند
        user.save(using=self._db)
        return user

    def create_superuser(self, mobile, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        if not password:
            raise ValueError("مدیر کل باید رمز عبور داشته باشد.")
        return self.create_user(mobile, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class KYC(models.TextChoices):
        NONE = "none", "تکمیل نشده"
        PENDING = "pending", "در انتظار بررسی"
        VERIFIED = "verified", "احراز شده"
        REJECTED = "rejected", "رد شده"

    mobile = models.CharField("موبایل", max_length=11, unique=True)
    first_name = models.CharField("نام", max_length=60, blank=True)
    last_name = models.CharField("نام خانوادگی", max_length=80, blank=True)
    national_code = EncryptedCharField("کد ملی (رمزنگاری‌شده)", blank=True)
    national_code_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    birth_date = models.DateField("تاریخ تولد", null=True, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    alert_email_hash = models.CharField(max_length=64, blank=True, editable=False)
    kyc_status = models.CharField("وضعیت احراز هویت", max_length=10, choices=KYC.choices, default=KYC.NONE)
    kyc_verified_at = models.DateTimeField("زمان احراز", null=True, blank=True)
    kyc_note = models.CharField("یادداشت احراز", max_length=200, blank=True)
    marketing_opt_in = models.BooleanField("رضایت دریافت پیامک تبلیغاتی", default=False)
    accepted_terms_at = models.DateTimeField("پذیرش قوانین", null=True, blank=True)

    is_active = models.BooleanField("فعال", default=True)
    is_staff = models.BooleanField("کارمند", default=False)
    date_joined = models.DateTimeField("عضویت", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "mobile"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"
        constraints = [
            models.UniqueConstraint(fields=["national_code_hash"], condition=~models.Q(national_code_hash=""),
                                    name="uniq_national_code"),
        ]

    def __str__(self):
        return self.get_full_name() or self.mobile

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name or self.mobile

    @property
    def is_kyc_verified(self):
        return self.kyc_status == self.KYC.VERIFIED

    @property
    def profile_complete(self):
        return bool(self.first_name and self.last_name and self.national_code)

    @property
    def masked_national_code(self):
        return mask_national_code(self.national_code)

    def set_national_code(self, code: str):
        self.national_code = code
        self.national_code_hash = keyed_hash(code)


class OTPCode(models.Model):
    """کد یکبار مصرف. خود کد ذخیره نمی‌شود، فقط هش آن."""

    mobile = models.CharField(max_length=11, db_index=True)
    code_hash = models.CharField(max_length=64)
    purpose = models.CharField(max_length=20, default="login")
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "کد تایید"
        verbose_name_plural = "کدهای تایید"
        indexes = [models.Index(fields=["mobile", "-created_at"])]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at


class PriceAlert(models.Model):
    class Direction(models.TextChoices):
        ABOVE = 'above', 'بالاتر یا مساوی'
        BELOW = 'below', 'پایین‌تر یا مساوی'

    class Channel(models.TextChoices):
        SMS = 'sms', 'پیامک'
        EMAIL = 'email', 'ایمیل'

    class State(models.TextChoices):
        ACTIVE = 'active', 'در انتظار قیمت هدف'
        READY = 'ready', 'در صف ارسال'
        SENDING = 'sending', 'در حال ارسال'
        ACCEPTED = 'accepted', 'پذیرفته‌شده توسط سرویس ارسال'
        FAILED = 'failed', 'ارسال ناموفق'
        UNKNOWN = 'unknown', 'وضعیت ارسال نامشخص'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='price_alerts')
    target_toman = models.PositiveBigIntegerField('قیمت هدف به تومان')
    direction = models.CharField('شرط', max_length=5, choices=Direction.choices)
    channel = models.CharField('روش اطلاع‌رسانی', max_length=5, choices=Channel.choices)
    state = models.CharField('وضعیت', max_length=8, choices=State.choices, default=State.ACTIVE, db_index=True)
    armed_at = models.DateTimeField(default=timezone.now)
    observed_at = models.DateTimeField(null=True, blank=True)
    observed_rial = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    delivery_started_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-armed_at', '-id']
        constraints = [models.CheckConstraint(condition=models.Q(target_toman__gt=0), name='positive_alert_target')]
