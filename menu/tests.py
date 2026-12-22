from importlib import import_module
from io import StringIO

from django.apps import apps
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.db import connection
from django.urls import reverse

from core.testing import TestCase
from orders.models import Order, OrderItem

from .demo_data import DISHES
from .models import Category, Dish, Review


class MenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rolls = Category.objects.create(name="Rolls", slug="rolls")
        cls.bowls = Category.objects.create(name="Bowls", slug="bowls")
        cls.salmon = Dish.objects.create(
            name="Salmon Roll", category=cls.rolls, price="12", is_raw=True
        )
        cls.tofu = Dish.objects.create(
            name="Tofu Bowl", category=cls.bowls, price="9", is_vegetarian=True
        )
        cls.hidden = Dish.objects.create(
            name="Draft", category=cls.rolls, price="1", is_published=False
        )
        cls.user = User.objects.create_user("sam", "sam@example.com", "pass-12345-x")

    def names(self, **params):
        return [d.name for d in self.client.get(reverse("menu:list"), params).context["dishes"]]

    def test_drafts_are_hidden(self):
        self.assertNotIn("Draft", self.names())
        self.assertEqual(self.client.get(self.hidden.get_absolute_url()).status_code, 404)

    def test_filters_and_sorting(self):
        self.assertEqual(self.names(q="salm"), ["Salmon Roll"])
        self.assertEqual(self.names(category="bowls"), ["Tofu Bowl"])
        self.assertEqual(self.names(diet="vegetarian"), ["Tofu Bowl"])
        self.assertEqual(self.names(sort="price"), ["Tofu Bowl", "Salmon Roll"])
        self.assertEqual(self.names(sort="-price"), ["Salmon Roll", "Tofu Bowl"])
        self.assertEqual(len(self.names(sort="nonsense")), 2)

    def test_categories_follow_their_position(self):
        Category.objects.filter(slug="bowls").update(position=5)
        self.assertEqual([c.slug for c in Category.objects.with_dishes()], ["rolls", "bowls"])

    def test_partial_response_has_no_layout(self):
        response = self.client.get(reverse("menu:list"), headers={"X-Partial": "1"})
        self.assertNotContains(response, "<html")

    def test_slugs_are_unique(self):
        again = Dish.objects.create(name="Salmon Roll", category=self.rolls, price="5")
        self.assertEqual(again.slug, "salmon-roll-2")

    def test_missing_dish_is_404_and_old_urls_redirect(self):
        self.assertEqual(self.client.get("/menu/unknown/").status_code, 404)
        self.assertRedirects(self.client.get("/posts/Salmon-Roll"), "/menu/Salmon-Roll/", 301)

    def test_only_customers_who_received_a_dish_can_review_it(self):
        url = reverse("menu:review", args=[self.salmon.slug])
        self.client.force_login(self.user)
        self.client.post(url, {"rating": 5})
        self.assertEqual(Review.objects.count(), 0)

        order = Order.objects.create(
            user=self.user, name="S", email="s@example.com", phone="5550101234", subtotal=12
        )
        OrderItem.objects.create(
            order=order, dish=self.salmon, name="Salmon Roll", price=12, quantity=1
        )
        self.client.post(url, {"rating": 5})
        self.assertEqual(Review.objects.count(), 0)

        Order.objects.update(status=Order.Status.COMPLETED)
        self.assertEqual(self.client.post(url, {"rating": 9}).status_code, 422)
        self.client.post(url, {"rating": 5})
        self.client.post(url, {"rating": 3})
        self.assertEqual(Review.objects.get().rating, 3)

    def test_favourite_toggles(self):
        url = reverse("menu:favourite", args=[self.salmon.slug])
        json = {"Accept": "application/json"}
        self.assertEqual(self.client.post(url, headers=json).status_code, 401)
        self.client.force_login(self.user)
        self.assertTrue(self.client.post(url, headers=json).json()["favourite"])
        self.assertFalse(self.client.post(url, headers=json).json()["favourite"])

    def test_favourite_ignores_external_next(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("menu:favourite", args=["salmon-roll"]), {"next": "https://evil.example/"}
        )
        self.assertRedirects(response, self.salmon.get_absolute_url())


class DataTests(TestCase):
    def test_seed_is_repeatable_and_keeps_edits(self):
        call_command("seed_demo", stdout=StringIO())
        count = Dish.objects.count()
        Dish.objects.filter(name="Miso Soup").update(price="99")
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Dish.objects.count(), count)
        self.assertEqual(Dish.objects.get(name="Miso Soup").price, 99)

    def test_old_posts_are_imported(self):
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE TABLE posts_post (id integer, title text, body text, slug text, banner text)"
            )
            cursor.executemany(
                "INSERT INTO posts_post VALUES (%s, %s, %s, %s, %s)",
                [
                    (1, "Roll", "price : 20$", "My-Roll", "a.png"),
                    (2, "test", "asdasd", "my-roll", "fallback.png"),
                ],
            )
        migration = import_module("menu.migrations.0002_import_old_posts")
        migration.import_posts(apps, type("Editor", (), {"connection": connection}))
        roll, junk = Dish.objects.get(name="Roll"), Dish.objects.get(name="test")
        self.assertEqual((roll.price, roll.slug, roll.is_published), (20, "my-roll", True))
        self.assertEqual(
            (junk.slug, junk.is_published, junk.description), ("my-roll-2", False, "asdasd")
        )

    def test_every_demo_dish_has_its_photo(self):
        for row in DISHES:
            self.assertTrue(finders.find(f"image/dishes/{row[3]}.webp"), row[1])
