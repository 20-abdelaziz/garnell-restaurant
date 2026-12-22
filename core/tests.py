import re
from io import StringIO
from pathlib import Path

from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils.translation import override

from core.testing import TestCase
from menu.models import Category, Dish, DishTranslation

from .models import ContactMessage, Restaurant


class PageTests(TestCase):
    def test_public_pages_render(self):
        for name in [
            "core:home",
            "core:about",
            "core:contact",
            "menu:list",
            "orders:cart",
            "book_table:book",
            "book_table:find",
            "users:login",
            "users:register",
            "users:reset",
        ]:
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_unknown_page_is_404(self):
        self.assertEqual(self.client.get("/nope/").status_code, 404)

    def test_contact_message_is_saved(self):
        data = {"name": "A", "email": "a@example.com", "subject": "Hi", "message": "Hello"}
        self.assertRedirects(
            self.client.post(reverse("core:contact"), data), reverse("core:contact")
        )
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_bot_message_is_dropped(self):
        data = {
            "name": "A",
            "email": "a@example.com",
            "subject": "Hi",
            "message": "x",
            "website": "spam",
        }
        self.client.post(reverse("core:contact"), data)
        self.assertEqual(ContactMessage.objects.count(), 0)


class RestaurantTests(TestCase):
    def test_settings_come_from_the_database(self):
        restaurant = Restaurant.load()
        restaurant.name, restaurant.delivery_fee, restaurant.max_party = "Kaiten", 7, 5
        restaurant.save()
        self.assertContains(self.client.get(reverse("core:home")), "Kaiten")
        self.assertContains(self.client.get(reverse("core:contact")), "EGP 7,")
        self.assertNotContains(self.client.get(reverse("book_table:book")), 'value="6"')

    def test_there_is_only_one_row(self):
        Restaurant(name="Second").save()
        self.assertEqual(Restaurant.objects.get().name, "Second")

    def test_impossible_hours_are_refused(self):
        restaurant = Restaurant.load()
        restaurant.opens, restaurant.closes = restaurant.closes, restaurant.opens
        with self.assertRaises(ValidationError):
            restaurant.full_clean()


class LanguageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())

    def test_every_public_page_in_every_language(self):
        for language in ("ar", "fr", "es"):
            for name in ("core:home", "core:about", "core:contact", "menu:list", "book_table:book"):
                with self.subTest(f"{language} {name}"), override(language):
                    url = reverse(name)
                    self.assertTrue(url.startswith(f"/{language}/"))
                    self.assertContains(self.client.get(url), f'<html lang="{language}"')

    def test_arabic_is_right_to_left_with_translated_content(self):
        page = self.client.get("/ar/menu/")
        self.assertContains(page, 'dir="rtl"')
        self.assertContains(page, "نيجيري سلمون")
        self.assertNotContains(page, "Salmon Nigiri")
        self.assertContains(self.client.get("/ar/contact/"), "كم تكلفة التوصيل؟")

    def test_missing_translation_falls_back_to_english(self):
        DishTranslation.objects.filter(dish__name="Salmon Nigiri").delete()
        self.assertContains(self.client.get("/ar/menu/"), "Salmon Nigiri")

    def test_search_works_across_languages(self):
        for query in ("سلمون", "saumon", "salmon"):
            self.assertContains(self.client.get("/menu/", {"q": query}), "Salmon Nigiri")

    def test_switcher_keeps_the_page_and_its_filters(self):
        page = self.client.get("/ar/menu/?q=tuna")
        self.assertContains(page, 'href="/menu/?q=tuna"')
        self.assertContains(page, 'href="/fr/menu/?q=tuna"')

    def test_scripts_get_numbers_without_a_decimal_comma(self):
        dish = Dish.objects.get(name="Iced Matcha")
        self.client.post(reverse("orders:cart_update", args=[dish.pk]))
        self.assertContains(self.client.get("/fr/order/checkout/"), 'data-subtotal="125.00"')


class QueryCountTests(TestCase):
    """The number of queries must not grow with the number of rows."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())

    def queries(self, url):
        cache.clear()
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(captured)

    def test_pages_do_not_query_per_dish(self):
        category = Category.objects.first()
        for url in ("/", "/ar/", "/menu/", "/ar/menu/"):
            before = self.queries(url)
            for n in range(15):
                Dish.objects.create(name=f"Extra {n} {url}", category=category, price=5)
            self.assertEqual(self.queries(url), before, url)
            self.assertLessEqual(before, 9, url)


class StylesheetTests(SimpleTestCase):
    def test_both_dark_themes_have_the_same_colours(self):
        css = Path(finders.find("css/app.css")).read_text(encoding="utf-8")
        blocks = re.findall(r"color-scheme: dark;(.*?)\}", css, re.S)
        system, switch = (re.findall(r"(--[\w-]+): (.+?);", block) for block in blocks)
        self.assertEqual(system, switch)
        self.assertNotIn(": light-dark(", css)
