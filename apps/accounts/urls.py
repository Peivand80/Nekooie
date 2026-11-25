from django.urls import path

from . import alert_views, views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("verify/", views.verify_view, name="verify"),
    path("resend/", views.resend_view, name="resend"),
    path("logout/", views.logout_view, name="logout"),
    path("complete-profile/", views.complete_profile, name="complete_profile"),
    path("", views.dashboard, name="dashboard"),
    path("alerts/add/", alert_views.create, name="create_alert"),
    path("alerts/<int:pk>/edit/", alert_views.edit, name="edit_alert"),
    path("alerts/<int:pk>/delete/", alert_views.delete, name="delete_alert"),
    path("alerts/email/request/", alert_views.request_email, name="request_alert_email"),
    path("alerts/email/confirm/<str:token>/", alert_views.confirm_email, name="confirm_alert_email"),
    path("profile/", views.profile, name="profile"),
    path("profile/export/", views.export_my_data, name="export"),
    path("profile/deactivate/", views.deactivate_account, name="deactivate"),
]
