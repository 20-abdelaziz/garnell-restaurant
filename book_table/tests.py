import random
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from core.testing import TestCase

from .availability import first_open_date, slots_for
from .models import Reservation

DAY = date(2030, 6, 10)


class BookingTests(TestCase):
    def setUp(self):
        # Freeze the clock at 3 PM the day before.
        self.set_now(datetime(2030, 6, 9, 15, 0))

    def set_now(self, moment):
        patcher = patch("django.utils.timezone.now", return_value=timezone.make_aware(moment))
        patcher.start()
        self.addCleanup(patcher.stop)

    def reserve(self, at, guests, **extra):
        return Reservation.objects.create(
            name="X", email="x@example.com", date=DAY, time=at, guests=guests, **extra
        )

    def free(self, at, guests, day=DAY):
        return next(s["available"] for s in slots_for(day, guests) if s["time"] == at)

    def book(self, **changes):
        data = {
            "date": DAY.isoformat(),
            "time": "19:00",
            "guests": 4,
            "name": "Sam",
            "email": "sam@example.com",
            "phone": "+20 100 000 0000",
            **changes,
        }
        return self.client.post(reverse("book_table:book"), data)

    def test_booking_is_saved_and_confirmed(self):
        response = self.book()
        reservation = Reservation.objects.get()
        self.assertRedirects(response, reservation.get_absolute_url())
        self.assertIn(reservation.code, mail.outbox[0].body)

    def test_capacity_counts_overlapping_parties_only(self):
        self.reserve(time(19, 0), 30)
        self.assertTrue(self.free(time(19, 0), 10))
        self.assertFalse(self.free(time(19, 0), 11))
        self.assertFalse(self.free(time(18, 0), 11))
        self.assertFalse(self.free(time(20, 0), 11))
        self.assertTrue(self.free(time(17, 30), 11))
        self.assertTrue(self.free(time(20, 30), 11))

    def test_parties_that_never_meet_are_not_added_together(self):
        self.reserve(time(18, 0), 25)
        self.reserve(time(19, 30), 25)
        self.assertTrue(self.free(time(19, 0), 12))

    def test_cancelled_booking_frees_seats(self):
        self.reserve(time(19, 0), 40, status="cancelled")
        self.assertTrue(self.free(time(19, 0), 12))

    def test_full_slot_is_refused_on_submit(self):
        self.reserve(time(19, 0), 38)
        self.assertContains(self.book(), "no longer available")
        self.assertEqual(Reservation.objects.count(), 1)

    def test_invalid_bookings_are_refused(self):
        for changes in (
            {"date": "2030-06-08"},
            {"date": "2031-01-01"},
            {"time": "04:11"},
            {"time": "19:10"},
            {"time": ""},
            {"guests": 0},
            {"guests": 13},
            {"date": "nonsense"},
            {"phone": "x"},
        ):
            with self.subTest(changes):
                self.assertEqual(self.book(**changes).status_code, 200)
        self.assertFalse(Reservation.objects.exists())

    def test_same_day_needs_notice(self):
        today = DAY - timedelta(days=1)
        self.assertFalse(self.free(time(15, 30), 2, today))
        self.assertTrue(self.free(time(16, 0), 2, today))

    def test_slots_endpoint(self):
        url = reverse("book_table:slots")
        slots = self.client.get(url, {"date": DAY, "guests": 2}).json()["slots"]
        self.assertEqual((slots[0]["time"], slots[-1]["time"]), ("12:00", "21:30"))
        self.assertEqual(self.client.get(url, {"date": "x"}).status_code, 400)

    def test_lookup_needs_matching_email(self):
        r = self.reserve(time(19, 0), 2)
        url = reverse("book_table:find")
        self.assertContains(
            self.client.post(url, {"code": r.code, "email": "y@example.com"}), "No booking matches"
        )
        self.assertRedirects(
            self.client.post(url, {"code": r.code.lower(), "email": "X@example.com"}),
            r.get_absolute_url(),
        )

    def test_cancel(self):
        r = self.reserve(time(19, 0), 2)
        self.client.post(reverse("book_table:cancel", args=[r.code]))
        r.refresh_from_db()
        self.assertEqual(r.status, "cancelled")

    def test_past_booking_cannot_be_cancelled(self):
        r = self.reserve(time(19, 0), 2)
        self.set_now(datetime(2030, 6, 11, 10, 0))
        self.client.post(reverse("book_table:cancel", args=[r.code]))
        r.refresh_from_db()
        self.assertEqual(r.status, "confirmed")

    def test_booking_belongs_to_logged_in_user(self):
        user = User.objects.create_user("sam", password="x")
        self.client.force_login(user)
        self.book()
        self.assertEqual(Reservation.objects.get().user, user)

    def test_matches_a_minute_by_minute_count(self):
        rng = random.Random(3)
        for _i in range(12):
            self.reserve(time(rng.randint(12, 21), rng.choice([0, 30])), rng.randint(1, 12))
        parties = [(r.time.hour * 60 + r.time.minute, r.guests) for r in Reservation.objects.all()]
        for slot in slots_for(DAY, 8):
            start = slot["time"].hour * 60 + slot["time"].minute
            peak = max(
                sum(g for s, g in parties if s <= minute < s + 90)
                for minute in range(start, start + 90)
            )
            self.assertEqual(slot["available"], peak + 8 <= 40, slot["time"])

    def test_first_open_date_skips_full_days_with_one_query(self):
        self.set_now(datetime(2030, 6, 9, 22, 0))
        for offset in range(3):
            for hour in (12, 13, 15, 16, 18, 19, 21):
                self.reserve_on(DAY + timedelta(days=offset), time(hour, 0), 40)
                self.reserve_on(DAY + timedelta(days=offset), time(hour, 30), 40)
        first_open_date(2)  # fills the restaurant cache
        with self.assertNumQueries(1):
            self.assertEqual(first_open_date(2), DAY + timedelta(days=3))

    def reserve_on(self, day, at, guests):
        Reservation.objects.create(
            name="X", email="x@example.com", date=day, time=at, guests=guests
        )
