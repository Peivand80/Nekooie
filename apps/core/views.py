from django import forms
from django.contrib import messages
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import cache_page

from apps.blog.views import published
from apps.chatbot.models import FAQ
from apps.shop.models import Product

from .models import Branch, ContactMessage
from .utils import get_client_ip, is_valid_mobile, normalize_mobile, rate_limited


def home(request):
    return render(request, "core/home.html", {
        "melted": Product.objects.filter(kind=Product.Kind.MELTED, sold_by_weight=True, is_active=True).order_by("-is_featured", "sort", "pk").first(),
        "products": Product.objects.filter(is_active=True, is_featured=True)[:4],
        "posts": published()[:3],
        "faqs": FAQ.objects.filter(is_active=True, show_on_faq_page=True)[:6],
    })


def trust(request):
    branches = Branch.objects.filter(is_active=True).prefetch_related("photos")
    return render(request, "core/trust.html", {"branches": branches})


def about(request):
    return render(request, "core/about.html")


class ContactForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.HiddenInput)  # تله ربات (honeypot)

    class Meta:
        model = ContactMessage
        fields = ["name", "mobile", "subject", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5}), "mobile": forms.TextInput(attrs={"dir": "ltr"})}

    def clean_mobile(self):
        m = normalize_mobile(self.cleaned_data["mobile"])
        if not is_valid_mobile(m):
            raise forms.ValidationError("شماره موبایل معتبر نیست.")
        return m


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data.get("website") or rate_limited(f"contact:{get_client_ip(request)}", 5, 3600):
            messages.error(request, "ارسال پیام ممکن نشد. بعداً تلاش کنید.")
        else:
            form.save()
            messages.success(request, "پیام شما ثبت شد؛ به‌زودی با شما تماس می‌گیریم.")
            return redirect("core:contact")
    return render(request, "core/contact.html", {"form": form, "branches": Branch.objects.filter(is_active=True)})


def faq(request):
    return render(request, "core/faq.html", {"faqs": FAQ.objects.filter(is_active=True, show_on_faq_page=True)})


def privacy(request):
    return render(request, "core/privacy.html")


def terms(request):
    return render(request, "core/terms.html")


@cache_page(3600)
def robots_txt(request):
    from django.conf import settings

    lines = ["User-agent: *", "Disallow: /account/", "Disallow: /payment/", "Disallow: /invoice/",
             "Disallow: /appointments/", f"Sitemap: {settings.SITE_URL}/sitemap.xml"]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def health(request):
    """برای مانیتورینگ (Uptime). فقط وضعیت، بدون جزئیات."""
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        cache.get("readiness-probe")
        return JsonResponse({"status": "ok"})
    except Exception:  # noqa: BLE001
        return JsonResponse({"status": "dependency_error"}, status=503)


def error_404(request, exception):
    return render(request, "404.html", status=404)


def error_500(request):
    return render(request, "500.html", status=500)
