from django import template

from apps.shop.price_shares import COMPONENTS, price_shares

register = template.Library()


@register.inclusion_tag("shop/_price_shares.html")
def price_share_bar(breakdown=None):
    shares = price_shares(breakdown)
    return {
        "shares": shares or [{"key": key, "label": label, "width": 0, "x": 0} for key, label in COMPONENTS],
        "has_total": bool(shares),
    }
