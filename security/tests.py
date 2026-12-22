import re
import time
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.testing import TestCase
from orders.models import Order

from . import totp
from .devices import device_name
from .models import SecurityEvent, TwoFactor

PASSWORD = "roll-with-it-42"


class TotpTests(SimpleTestCase):
    SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # the key used in RFC 6238

    def test_matches_the_published_examples(self):
        for moment, code in ((59, "287082"), (1111111109, "081804"), (2000000000, "279037")):
            self.assertEqual(totp.code_at(self.SECRET, moment // 30), code)

    def test_allows_one_step_of_drift_only(self):
        code = totp.code_at(self.SECRET, 100)
        self.assertEqual(totp.matching_step(self.SECRET, code, now=101 * 30), 100)
        self.assertIsNone(totp.matching_step(self.SECRET, code, now=102 * 30))
        self.assertIsNone(totp.matching_step(self.SECRET, "١٢٣٤٥٦", now=3000))


class DeviceNameTests(SimpleTestCase):
    def test_names(self):
        chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36"
        for agent, name in (
            (chrome, "Chrome, Windows"),
            (chrome + " Edg/131.0", "Edge, Windows"),
            ("Mozilla/5.0 (iPhone; like Mac OS X) Version/18.0 Safari/604.1", "Safari, iPhone"),
            ("curl/8.0", "curl/8.0"),
        ):
            self.assertEqual(device_name(agent), name)


class AccountCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("sam", "sam@example.com", PASSWORD)

    def log_in(self, password=PASSWORD, name="sam", client=None, **extra):
        data = {"username": name, "password": password}
        return (client or self.client).post(reverse("users:login"), data, **extra)

    def is_logged_in(self, client=None):
        return "_auth_user_id" in (client or self.client).session


class LoginThrottleTests(AccountCase):
    def test_blocked_after_five_wrong_passwords_even_with_the_right_one(self):
        for _i in range(5):
            self.assertContains(self.log_in("wrong"), "correct username")
        self.assertContains(self.log_in(), "Too many attempts")
        self.assertFalse(self.is_logged_in())

    def test_block_ends_after_fifteen_minutes(self):
        for _i in range(5):
            self.log_in("wrong")
        SecurityEvent.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        self.log_in()
        self.assertTrue(self.is_logged_in())

    def test_other_addresses_are_not_blocked(self):
        for _i in range(5):
            self.log_in("wrong")
        self.log_in(REMOTE_ADDR="10.0.0.9")
        self.assertTrue(self.is_logged_in())

    def test_one_address_cannot_try_many_accounts(self):
        for n in range(25):
            self.log_in("wrong", name=f"user{n}")
        self.assertContains(self.log_in(), "Too many attempts")

    def test_forwarded_header_cannot_dodge_the_limit(self):
        for n in range(5):
            self.log_in("wrong", HTTP_X_FORWARDED_FOR=f"10.0.0.{n}")
        self.assertContains(self.log_in(HTTP_X_FORWARDED_FOR="10.0.0.99"), "Too many attempts")

    def test_typed_username_is_not_stored(self):
        self.log_in("x", name="my-secret-typed-by-mistake")
        event = SecurityEvent.objects.get()
        self.assertNotIn("secret", str(vars(event)))

    def test_remember_me_controls_the_session(self):
        self.log_in()
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.client.logout()
        data = {"username": "sam", "password": PASSWORD, "remember": "on"}
        self.client.post(reverse("users:login"), data)
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_admin_uses_the_same_login(self):
        response = self.client.get("/admin/login/?next=/admin/")
        self.assertRedirects(response, "/users/login/?next=/admin/")


class TwoFactorTests(AccountCase):
    def turn_on(self):
        self.client.force_login(self.user)
        self.client.get(reverse("security:setup"))
        device = TwoFactor.objects.get()
        page = self.client.post(reverse("security:setup"), {"code": self.code(device)})
        # Setup used up the current code; go back so the next login can use it.
        TwoFactor.objects.update(last_step=0)
        self.client.logout()
        return TwoFactor.objects.get(), re.findall(
            r"[0-9A-F]{5}-[0-9A-F]{5}", page.content.decode()
        )

    def code(self, device):
        return totp.code_at(device.secret, int(time.time()) // totp.PERIOD)

    def verify(self, code):
        return self.client.post(reverse("security:verify"), {"code": code})

    def test_password_alone_is_not_enough(self):
        device, _codes = self.turn_on()
        self.assertRedirects(self.log_in(), reverse("security:verify"))
        self.assertFalse(self.is_logged_in())
        self.assertEqual(self.client.get(reverse("users:account")).status_code, 302)
        self.assertRedirects(self.verify(self.code(device)), reverse("users:account"))
        self.assertTrue(self.is_logged_in())

    def test_code_works_once(self):
        device, _codes = self.turn_on()
        code = self.code(device)
        self.assertTrue(device.use_code(code))
        self.assertFalse(device.use_code(code))

    def test_recovery_code_works_once(self):
        _device, codes = self.turn_on()
        self.assertEqual(len(codes), 8)
        self.log_in()
        self.verify(codes[0].lower())
        self.assertTrue(self.is_logged_in())
        self.client.logout()
        self.log_in()
        self.verify(codes[0])
        self.assertFalse(self.is_logged_in())

    def test_guessing_codes_is_limited(self):
        device, _codes = self.turn_on()
        self.log_in()
        for _i in range(5):
            self.verify("000000")
        self.assertContains(self.verify(self.code(device)), "Too many attempts")
        self.assertFalse(self.is_logged_in())

    def test_unconfirmed_setup_does_not_lock_anyone_out(self):
        self.client.force_login(self.user)
        self.client.get(reverse("security:setup"))
        self.client.logout()
        self.log_in()
        self.assertTrue(self.is_logged_in())

    def test_turning_off_needs_the_password(self):
        self.turn_on()
        self.client.force_login(self.user)
        self.client.post(reverse("security:off"), {"password": "wrong"})
        self.assertTrue(TwoFactor.objects.exists())
        self.client.post(reverse("security:off"), {"password": PASSWORD})
        self.assertFalse(TwoFactor.objects.exists())

    def test_verify_page_needs_a_password_first(self):
        self.assertRedirects(self.client.get(reverse("security:verify")), reverse("users:login"))


class SessionTests(AccountCase):
    def test_sign_out_other_devices(self):
        other = Client()
        self.log_in(client=other)
        self.log_in()
        self.client.post(reverse("security:sign_out_others"), {"password": PASSWORD})
        self.assertEqual(self.client.get(reverse("users:account")).status_code, 200)
        self.assertEqual(other.get(reverse("users:account")).status_code, 302)
        self.assertTrue(self.client.login(username="sam", password=PASSWORD))

    def test_changing_email_needs_the_password(self):
        self.client.force_login(self.user)
        data = {"first_name": "Sam", "last_name": "", "email": "new@example.com"}
        self.assertContains(self.client.post(reverse("users:profile"), data), "current password")
        self.client.post(reverse("users:profile"), {**data, "password": PASSWORD})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.client.post(reverse("users:profile"), {**data, "first_name": "Samir"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Samir")


class PageProtectionTests(AccountCase):
    def order(self, user):
        return Order.objects.create(
            user=user, name="S", email="s@example.com", phone="+15550101234", subtotal=10
        )

    def test_account_order_is_private(self):
        order = self.order(self.user)
        urls = [order.get_absolute_url(), reverse("orders:status", args=[order.code])]
        for url in urls:
            self.assertRedirects(
                self.client.get(url), f"/users/login/?next={order.get_absolute_url()}"
            )
        self.client.force_login(User.objects.create_user("eve", password="x"))
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.post(reverse("orders:cancel", args=[order.code]))
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(urls[0]).status_code, 200)

    def test_guest_order_opens_with_its_link(self):
        self.assertEqual(self.client.get(self.order(None).get_absolute_url()).status_code, 200)

    def test_headers(self):
        response = self.client.get(reverse("core:home"))
        self.assertIn("script-src 'self';", response["Content-Security-Policy"])
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertNotIn("Cache-Control", response)
        self.client.force_login(self.user)
        self.assertIn("no-store", self.client.get(reverse("users:account"))["Cache-Control"])

    def test_form_flooding_is_limited(self):
        data = {"name": "A", "email": "a@example.com", "subject": "Hi", "message": "Hello"}
        codes = [self.client.post(reverse("core:contact"), data).status_code for _i in range(6)]
        self.assertEqual(codes, [302] * 5 + [429])
        with override_settings(RATE_LIMITS=False):
            self.assertEqual(self.client.post(reverse("core:contact"), data).status_code, 302)

    def test_log_is_read_only_in_admin(self):
        admin = User.objects.create_superuser("boss", password="x")
        self.client.force_login(admin)
        event = SecurityEvent.objects.first()
        url = reverse("admin:security_securityevent_delete", args=[event.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
