from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.core.sitemaps import sitemaps

admin.site.site_header = "پنل مدیریت طلای نکویی"
admin.site.site_title = "مدیریت نکویی"
admin.site.index_title = "داشبورد مدیریت"

if settings.ADMIN_REQUIRE_2FA:
    from django_otp.admin import OTPAdminSite

    admin.site.__class__ = OTPAdminSite

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("ckeditor5/", include("django_ckeditor_5.urls")),
    path("", include("apps.core.urls")),
    path("account/", include("apps.accounts.urls")),
    path("prices/", include("apps.pricing.urls")),
    path("shop/", include("apps.shop.urls")),
    path("appointments/", include("apps.appointments.urls")),
    path("payment/", include("apps.payments.urls")),
    path("invoice/", include("apps.invoices.urls")),
    path("mag/", include("apps.blog.urls")),
    path("chatbot/", include("apps.chatbot.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "apps.core.views.error_404"
handler500 = "apps.core.views.error_500"
