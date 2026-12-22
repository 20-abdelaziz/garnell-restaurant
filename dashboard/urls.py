from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("orders/<int:pk>/status/", views.set_status, name="set_status"),
]
