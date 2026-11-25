from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("review/<str:code>/", views.review, name="review"),
    path("start/<str:code>/", views.start, name="start"),
    path("callback/<int:pk>/", views.callback, name="callback"),
    path("result/<int:pk>/", views.result, name="result"),
    path("sandbox/<str:authority>/", views.dummy_gateway, name="dummy"),
]
