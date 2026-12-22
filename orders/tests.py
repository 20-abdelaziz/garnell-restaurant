from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.urls import reverse

from core.models import Restaurant
from core.testing import TestCase
from menu.models import Category, Dish

from .models import Order
from .recommendations import bought_together

JSON = {"Accept": "application/json"}


class OrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Rolls", slug="rolls")
        Restaurant.objects.update_or_create(
            pk=1, defaults={"delivery_fee": 4, "free_delivery_from": 50}
        )
        cls.roll = Dish.objects.create(name="Roll", category=category, price="12.50")
        cls.gone = Dish.objects.create(
            name="Gone", category=category, price="5", is_available=False
        )
        cls.user = User.objects.create_user("sam", "sam@example.com", "pass-12345-x")

    def add(self, dish=None, **data):
        return self.client.post(
            reverse("orders:cart_update", args=[(dish or self.roll).pk]), data, headers=JSON
        )

    def checkout(self, **changes):
        data = {
            "fulfilment": "delivery",
            "name": "Sam",
            "email": "sam@example.com",
            "phone": "+20 100 000 0000",
            "address": "1 Example St",
            "payment": "cash",
            **changes,
        }
        return self.client.post(reverse("orders:checkout"), data)

    def test_cart_quantities(self):
        self.assertEqual(self.add(quantity=2).json()["count"], 2)
        self.assertEqual(self.add().json()["count"], 3)
        self.assertEqual(self.add(quantity=1, action="set").json()["count"], 1)
        self.assertEqual(self.add(quantity=500).json()["count"], 20)
        self.assertEqual(self.add(quantity=0, action="set").json()["count"], 0)

    def test_bad_cart_requests(self):
        for quantity in ("-3", "0", "abc"):
            self.assertEqual(self.add(quantity=quantity).status_code, 400)
        self.assertEqual(self.add(self.gone).status_code, 400)
        self.assertEqual(
            self.client.get(reverse("orders:cart_update", args=[self.roll.pk])).status_code, 405
        )

    def test_guest_order_with_delivery_fee(self):
        self.add(quantity=2)
        response = self.checkout()
        order = Order.objects.get()
        self.assertRedirects(response, order.get_absolute_url())
        self.assertEqual((order.subtotal, order.delivery_fee, order.total), (25, 4, 29))
        self.assertIsNone(order.user)
        self.assertEqual(len(mail.outbox), 1)
        self.assertRedirects(self.client.get(reverse("orders:checkout")), reverse("orders:cart"))

    def test_free_delivery_and_pickup(self):
        self.add(quantity=4)
        self.checkout()
        self.assertEqual(Order.objects.latest("pk").delivery_fee, 0)
        self.add()
        self.checkout(fulfilment="pickup", address="")
        self.assertEqual(Order.objects.latest("pk").total, Decimal("12.50"))

    def test_checkout_validation(self):
        self.add()
        self.assertContains(self.checkout(address=""), "We need an address")
        self.assertContains(self.checkout(phone="abc"), "valid phone")
        self.assertFalse(Order.objects.exists())

    def test_dish_sold_out_before_checkout(self):
        self.add()
        Dish.objects.filter(pk=self.roll.pk).update(is_available=False)
        self.assertRedirects(self.checkout(), reverse("orders:cart"))
        self.assertFalse(Order.objects.exists())

    def test_price_change_does_not_touch_past_orders(self):
        self.add()
        self.checkout()
        Dish.objects.filter(pk=self.roll.pk).update(price=99)
        self.assertEqual(Order.objects.get().items.get().price, Decimal("12.50"))

    def test_customer_can_cancel_only_before_preparation(self):
        self.add()
        self.checkout()
        order = Order.objects.get()
        Order.objects.update(status="preparing")
        self.client.post(reverse("orders:cancel", args=[order.code]))
        order.refresh_from_db()
        self.assertEqual(order.status, "preparing")
        Order.objects.update(status="pending")
        self.client.post(reverse("orders:cancel", args=[order.code]))
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")

    def test_reorder_only_own_orders(self):
        self.client.force_login(self.user)
        self.add(quantity=2)
        self.checkout()
        url = reverse("orders:reorder", args=[Order.objects.get().code])
        self.client.post(url)
        self.assertEqual(self.client.session["cart"], {str(self.roll.pk): 2})
        self.client.force_login(User.objects.create_user("other", password="x"))
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_dishes_bought_together(self):
        other = Dish.objects.create(name="Soup", category=self.roll.category, price=6)
        for _i in range(2):
            self.add()
            self.add(other)
            self.checkout()
        cache.clear()
        self.assertEqual(bought_together([self.roll.pk]), [other.pk])
        self.add()
        self.assertContains(self.client.get(reverse("orders:cart")), "Goes well with your order")
        Order.objects.update(status="cancelled")
        cache.clear()
        self.assertEqual(bought_together([self.roll.pk]), [])
