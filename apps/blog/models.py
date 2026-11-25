import re

import nh3
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django_ckeditor_5.fields import CKEditor5Field

from apps.core.models import TimeStamped
from apps.core.validators import validate_image, validate_video

APARAT_RE = re.compile(r"^https://www\.aparat\.com/(?:v|video/video/embed/videohash)/([A-Za-z0-9]+)")

ALLOWED_TAGS = {"p", "br", "h2", "h3", "h4", "strong", "b", "em", "i", "u", "a", "ul", "ol", "li", "blockquote",
                "figure", "figcaption", "img", "table", "thead", "tbody", "tr", "th", "td", "span", "hr"}
ALLOWED_ATTRS = {"a": {"href", "title", "target"}, "img": {"src", "alt", "width", "height"},
                 "*": {"class"}, "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan"}}


def validate_aparat(url):
    if url and not APARAT_RE.match(url):
        raise ValidationError("فقط لینک ویدیوی آپارات مجاز است (مثال: https://www.aparat.com/v/abc123).")


class Category(models.Model):
    title = models.CharField("عنوان", max_length=80)
    slug = models.SlugField("نامک", unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "دسته"
        verbose_name_plural = "دسته‌ها"

    def __str__(self):
        return self.title


class Post(TimeStamped):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"

    title = models.CharField("عنوان", max_length=200)
    slug = models.SlugField("نامک", max_length=220, unique=True, allow_unicode=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="دسته")
    excerpt = models.CharField("خلاصه", max_length=300, blank=True)
    cover = models.ImageField("تصویر شاخص", upload_to="blog/%Y/%m/", blank=True, validators=[validate_image])
    body = CKEditor5Field("متن", config_name="default", blank=True)
    video = models.FileField("فایل ویدیو (mp4/webm)", upload_to="blog/videos/%Y/%m/", blank=True,
                             validators=[validate_video])
    aparat_url = models.URLField("لینک ویدیو آپارات", blank=True, validators=[validate_aparat])
    status = models.CharField("وضعیت", max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("زمان انتشار", default=timezone.now)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, verbose_name="نویسنده")
    is_pinned = models.BooleanField("سنجاق در صفحه اصلی", default=False)
    views = models.PositiveIntegerField("بازدید", default=0, editable=False)
    seo_title = models.CharField("عنوان سئو", max_length=70, blank=True)
    seo_description = models.CharField("توضیح متا (سئو)", max_length=160, blank=True)

    class Meta:
        verbose_name = "مطلب"
        verbose_name_plural = "مطالب مجله"
        ordering = ["-is_pinned", "-published_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:detail", args=[self.slug])

    def save(self, *args, **kwargs):
        # حتی محتوای ادمین هم پاک‌سازی می‌شود (دفاع در عمق در برابر XSS)
        self.body = nh3.clean(self.body or "", tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                              url_schemes={"http", "https", "mailto"}, link_rel="noopener noreferrer")
        super().save(*args, **kwargs)

    @property
    def aparat_embed(self):
        m = APARAT_RE.match(self.aparat_url or "")
        return f"https://www.aparat.com/video/video/embed/videohash/{m.group(1)}/vt/frame" if m else ""


class PostImage(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField("تصویر", upload_to="blog/gallery/%Y/%m/", validators=[validate_image])
    caption = models.CharField("توضیح", max_length=150, blank=True)

    class Meta:
        verbose_name = "تصویر گالری"
        verbose_name_plural = "گالری"
