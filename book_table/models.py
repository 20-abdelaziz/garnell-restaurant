import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import Restaurant

# No 0/O or 1/I, so a code can be read out over the phone.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(10))


class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", _("Confirmed")
        CANCELLED = "cancelled", _("Cancelled")

    code = models.CharField(max_length=12, unique=True, default=generate_code, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reservations",
    )
    name = models.CharField(_("full name"), max_length=100)
    email = models.EmailField(_("email"))
    phone = models.CharField(max_length=20, blank=True)
    date = models.DateField(_("date"))
    time = models.TimeField(_("time"))
    guests = models.PositiveIntegerField(_("guests"), validators=[MinValueValidator(1)])
    notes = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-date", "-time"]
        indexes = [
            # Covers the availability query completely.
            models.Index(fields=["status", "date", "time", "guests"]),
            models.Index(fields=["user", "-date"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(guests__gt=0), name="booking_has_guests")
        ]

    def __str__(self):
        return f"{self.name}, {self.guests} guests on {self.date} at {self.time:%H:%M}"

    def get_absolute_url(self):
        return reverse("book_table:detail", args=[self.code])

    @property
    def starts_at(self):
        return timezone.make_aware(datetime.combine(self.date, self.time))

    @property
    def is_upcoming(self):
        return self.status == self.Status.CONFIRMED and self.starts_at > timezone.now()

    @property
    def ends_at(self):
        return self.starts_at + timedelta(minutes=Restaurant.load().seating_minutes)
