"""Availability of customer-facing operations during a staged launch."""
from django.conf import settings
from django.shortcuts import render

from apps.accounts.sms import otp_available


def availability(request):
    sms_ready = otp_available()
    return {
        "sms_login_available": sms_ready,
        "checkout_available": sms_ready and settings.PAYMENT_GATEWAY != "disabled",
    }


class LaunchAvailabilityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        route = request.resolver_match.view_name
        state = availability(request)
        if route in {"accounts:login", "accounts:resend", "accounts:verify"} and not state["sms_login_available"]:
            return render(request, "core/launch_status.html", {"login_unavailable": True},
                          status=200 if request.method in {"GET", "HEAD"} else 503)
        if route in {"shop:order_create", "payments:start", "appointments:choose"} and not state["checkout_available"]:
            return render(request, "core/launch_status.html", status=503)
        return None
