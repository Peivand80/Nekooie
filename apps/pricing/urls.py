from django.urls import path

from . import views

app_name = "pricing"

urlpatterns = [
    path("", views.prices_page, name="prices"),
    path("calculator/", views.calculator_page, name="calculator"),
    path("api/current/", views.api_current, name="api_current"),
    path("api/history/<slug:symbol>/", views.api_history, name="api_history"),
    path("api/shop-rates/", views.api_shop_rates, name="api_shop_rates"),
]
