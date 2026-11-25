from django.conf import settings
from django.http import HttpResponseNotFound

from .utils import get_client_ip


class SecurityHeadersMiddleware:
    """افزودن Content-Security-Policy و Permissions-Policy به همه پاسخ‌ها."""

    def __init__(self, get_response):
        self.get_response = get_response
        policy = getattr(settings, "CSP_POLICY", {})
        self.csp = "; ".join(f"{k} {' '.join(v)}" for k, v in policy.items())

    def __call__(self, request):
        response = self.get_response(request)
        if self.csp and "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = self.csp
        response.setdefault(
            "Permissions-Policy",
            "geolocation=(), camera=(), microphone=(), payment=(), usb=(), interest-cohort=()",
        )
        if request.path.startswith(("/account/", "/" + settings.ADMIN_URL, "/invoice/", "/payment/")):
            response["Cache-Control"] = "no-store"
        return response


class AdminAccessMiddleware:
    """محدودسازی دسترسی به پنل ادمین بر اساس آی‌پی (اختیاری)."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefix = "/" + settings.ADMIN_URL
        self.allowed = set(settings.ADMIN_ALLOWED_IPS)

    def __call__(self, request):
        if self.allowed and request.path.startswith(self.prefix):
            if get_client_ip(request) not in self.allowed:
                return HttpResponseNotFound()
        return self.get_response(request)
