from django.conf import settings

from .models import SiteSettings


def site_context(request):
    return {
        "site": SiteSettings.load(),
        "SITE_URL": settings.SITE_URL,
    }
