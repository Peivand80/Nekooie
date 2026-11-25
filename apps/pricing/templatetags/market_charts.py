from django import template

from apps.pricing.history import homepage_series

register = template.Library()


@register.inclusion_tag("pricing/_home_markets.html")
def home_market_charts():
    return {"markets": homepage_series()}
