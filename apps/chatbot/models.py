from django.db import models


class FAQ(models.Model):
    question = models.CharField("پرسش", max_length=200)
    keywords = models.CharField("کلیدواژه‌ها (با ویرگول جدا کنید)", max_length=300,
                                help_text="مثال: مرجوعی, بازگشت, پس دادن")
    answer = models.TextField("پاسخ")
    link = models.CharField("لینک مرتبط (اختیاری)", max_length=200, blank=True)
    show_on_faq_page = models.BooleanField("نمایش در صفحه پرسش‌های متداول", default=True)
    sort = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "پرسش متداول"
        verbose_name_plural = "پرسش‌های متداول (چت‌بات)"
        ordering = ["sort"]

    def __str__(self):
        return self.question


class ChatLog(models.Model):
    """برای بهبود پاسخ‌ها؛ بدون ذخیره هویت کاربر. پس از ۳۰ روز قابل حذف."""

    message = models.CharField(max_length=500)
    intent = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "پیام چت‌بات"
        verbose_name_plural = "گزارش پرسش‌های چت‌بات"
        ordering = ["-created_at"]
