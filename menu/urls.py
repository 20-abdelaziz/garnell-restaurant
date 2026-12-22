from django.urls import path

from . import views

app_name = "menu"

urlpatterns = [
    path("", views.dish_list, name="list"),
    path("<slug:slug>/", views.dish_detail, name="detail"),
    path("<slug:slug>/review/", views.review, name="review"),
    path("<slug:slug>/favourite/", views.toggle_favourite, name="favourite"),
]
