import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import Client
from django.urls import reverse

from core.testing import TestCase

PASSWORD = "roll-with-it-42"


class AccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("sam", "sam@example.com", PASSWORD)

    def register(self, **changes):
        data = {
            "username": "new",
            "email": "new@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
            **changes,
        }
        return self.client.post(reverse("users:register"), data)

    def test_register_logs_in(self):
        self.assertRedirects(self.register(), reverse("menu:list"))
        self.assertEqual(self.client.get(reverse("users:account")).status_code, 200)

    def test_register_refuses_duplicates_and_weak_passwords(self):
        self.assertContains(self.register(email="SAM@example.com"), "already exists")
        self.assertContains(self.register(username="a@b.co"), "contain @")
        self.assertEqual(self.register(password1="123", password2="123").status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_login_with_username_or_email(self):
        for name in ("sam", "Sam@Example.com"):
            self.client.logout()
            response = self.client.post(
                reverse("users:login"), {"username": name, "password": PASSWORD}
            )
            self.assertRedirects(response, reverse("users:account"))

    def test_login_ignores_external_next(self):
        data = {"username": "sam", "password": PASSWORD, "next": "https://evil.example/"}
        self.assertRedirects(
            self.client.post(reverse("users:login"), data), reverse("users:account")
        )

    def test_csrf_is_enforced(self):
        strict = Client(enforce_csrf_checks=True)
        for name in ("users:login", "users:register", "book_table:book"):
            self.assertEqual(strict.post(reverse(name), {}).status_code, 403)

    def test_account_needs_login_and_logout_works(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(reverse("users:logout")), reverse("core:home"))
        self.assertEqual(self.client.get(reverse("users:account")).status_code, 302)

    def test_password_reset_round_trip(self):
        self.client.post(reverse("users:reset"), {"email": "sam@example.com"})
        path = re.search(r"http://[^/]+(/\S+)", mail.outbox[0].body)[1]
        page = self.client.get(path, follow=True)
        new = "another-good-one-7"
        self.client.post(page.request["PATH_INFO"], {"new_password1": new, "new_password2": new})
        self.assertTrue(self.client.login(username="sam", password=new))
