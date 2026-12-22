from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("cart/", views.cart_detail, name="cart"),
    path("cart/<int:pk>/", views.cart_update, name="cart_update"),
    path("checkout/", views.checkout, name="checkout"),
    path("<uuid:code>/", views.order_detail, name="detail"),
    path("<uuid:code>/status/", views.order_status, name="status"),
    path("<uuid:code>/cancel/", views.cancel, name="cancel"),
    path("<uuid:code>/reorder/", views.reorder, name="reorder"),
]
