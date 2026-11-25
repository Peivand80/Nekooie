from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.product_list, name="products"),
    path("api/quote/", views.api_quote, name="api_quote"),
    path("order/new/", views.order_create, name="order_create"),
    path("orders/", views.my_orders, name="my_orders"),
    path("orders/<str:code>/", views.order_detail, name="order_detail"),
    path("orders/<str:code>/cancel/", views.order_cancel, name="order_cancel"),
    path("p/<str:slug>/", views.product_detail, name="product"),
]
