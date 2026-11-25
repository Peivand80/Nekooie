from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("choose/<str:code>/", views.choose, name="choose"),
    path("desk/", views.desk, name="desk"),
]
