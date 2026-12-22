from django.urls import path

from . import views

app_name = "security"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("verify/", views.verify, name="verify"),
    path("two-step/", views.two_factor_setup, name="setup"),
    path("two-step/off/", views.two_factor_off, name="off"),
    path("sign-out-others/", views.sign_out_others, name="sign_out_others"),
]
