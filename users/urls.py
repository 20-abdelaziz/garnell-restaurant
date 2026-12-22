from django.contrib.auth.views import LogoutView
from django.urls import path

from security.throttle import rate_limit

from . import views

app_name = "users"

urlpatterns = [
    path("", views.account, name="account"),
    path("profile/", rate_limit("profile", 20, 3600)(views.profile), name="profile"),
    path("register/", views.register, name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path(
        "password/",
        rate_limit("password", 20, 3600)(views.PasswordChangeView.as_view()),
        name="password",
    ),
    path(
        "reset/",
        rate_limit("reset", 5, 3600)(views.PasswordResetView.as_view()),
        name="reset",
    ),
    path(
        "reset/<uidb64>/<token>/",
        views.PasswordResetConfirmView.as_view(),
        name="reset_confirm",
    ),
]
