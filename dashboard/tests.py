from django.contrib.auth.models import User
from django.urls import reverse

from core.testing import TestCase
from orders.models import Order


class DashboardTests(TestCase):
    def setUp(self):
        self.url = reverse("dashboard:overview")
        self.staff = User.objects.create_user("boss", password="x", is_staff=True)
        self.order = Order.objects.create(
            name="S", email="s@example.com", phone="5550101234", subtotal=30, delivery_fee=4
        )

    def move(self, status):
        self.client.post(reverse("dashboard:set_status", args=[self.order.pk]), {"status": status})
        self.order.refresh_from_db()
        return self.order.status

    def test_access(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('users:login')}?next={self.url}")
        self.client.force_login(User.objects.create_user("guest", password="x"))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_totals_ignore_cancelled_orders(self):
        Order.objects.create(
            name="C", email="c@example.com", phone="5550101234", subtotal=500, status="cancelled"
        )
        self.client.force_login(self.staff)
        context = self.client.get(self.url).context
        self.assertEqual(
            (context["revenue"], context["order_total"], context["average"]), (34, 1, 34)
        )

    def test_status_moves_one_step_at_a_time(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.move("completed"), "pending")
        self.assertEqual(self.move("preparing"), "preparing")
        self.assertEqual(self.move("ready"), "ready")
        self.assertEqual(self.move("completed"), "completed")
        self.assertEqual(self.move("cancelled"), "completed")
