from django.urls import path

from . import views

app_name = "book_table"

urlpatterns = [
    path("", views.book, name="book"),
    path("slots/", views.slots, name="slots"),
    path("find/", views.find, name="find"),
    path("<str:code>/", views.detail, name="detail"),
    path("<str:code>/cancel/", views.cancel, name="cancel"),
]
