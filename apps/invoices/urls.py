from django.urls import path

from . import views

app_name = "invoices"

urlpatterns = [
    path("", views.my_invoices, name="list"),
    path("v/<str:token>/", views.verify, name="verify"),
    path("<str:number>/", views.detail, name="detail"),
]
