from datetime import time
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from .formatting import money
from .translation import TranslatedModel, TranslatedQuerySet, Translation
from .validators import phone_validator


class Restaurant(models.Model):
    """The restaurant's details and rules. There is exactly one row, edited in the admin."""

    CACHE_KEY = "restaurant"

    name = models.CharField(max_length=60, default="Garnell")
    address = models.CharField(max_length=200, default="12 Example Street, Zamalek, Cairo")
    phone = models.CharField(max_length=20, default="+20 2 0000 0000", validators=[phone_validator])
    email = models.EmailField(default="garnell@restaurant.com")
    opens = models.TimeField(default=time(12, 0))
    closes = models.TimeField(default=time(23, 0))
    last_seating = models.TimeField(default=time(21, 30))
    seats = models.PositiveSmallIntegerField(default=40, validators=[MinValueValidator(1)])
    max_party = models.PositiveSmallIntegerField(
        default=12, validators=[MinValueValidator(1), MaxValueValidator(50)]
    )
    slot_minutes = models.PositiveSmallIntegerField(
        default=30,
        validators=[MinValueValidator(5), MaxValueValidator(240)],
        help_text="Minutes between two bookable times.",
    )
    seating_minutes = models.PositiveSmallIntegerField(
        default=90,
        validators=[MinValueValidator(15), MaxValueValidator(480)],
        help_text="How long a party keeps its table.",
    )
    booking_window_days = models.PositiveSmallIntegerField(
        default=60, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    booking_notice_minutes = models.PositiveSmallIntegerField(default=60)
    delivery_fee = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal("40.00"), validators=[MinValueValidator(0)]
    )
    free_delivery_from = models.DecimalField(
        max_digits=7, decimal_places=2, default=Decimal("800.00"), validators=[MinValueValidator(0)]
    )

    class Meta:
        verbose_name = verbose_name_plural = "restaurant"
        constraints = [
            models.CheckConstraint(condition=models.Q(pk=1), name="only_one_restaurant"),
            models.CheckConstraint(
                condition=models.Q(opens__lt=models.F("last_seating"))
                & models.Q(last_seating__lt=models.F("closes")),
                name="opening_hours_in_order",
            ),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    def clean(self):
        if not self.opens < self.last_seating < self.closes:
            raise ValidationError(_("Opening, last seating and closing times must be in order."))
        if self.max_party > self.seats:
            raise ValidationError(_("The largest party can't be bigger than the room."))

    @classmethod
    def load(cls):
        """The restaurant row, cached because every page needs it."""
        restaurant = cache.get(cls.CACHE_KEY)
        if restaurant is None:
            restaurant, _created = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, restaurant, 60)
        return restaurant


class Faq(TranslatedModel):
    question = models.CharField(max_length=160)
    answer = models.TextField(
        help_text="May use {delivery_fee}, {free_delivery_from} and {max_party}; "
        "they follow the restaurant's settings."
    )
    position = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    objects = TranslatedQuerySet.as_manager()

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "FAQ"

    def __str__(self):
        return self.question

    @property
    def title(self):
        return self.tr("question")

    @property
    def filled_answer(self):
        text = self.tr("answer")
        restaurant = Restaurant.load()
        for name in ("delivery_fee", "free_delivery_from", "max_party"):
            value = getattr(restaurant, name)
            if name != "max_party":
                value = money(value)
            text = text.replace(f"{{{name}}}", str(value))
        return text


class FaqTranslation(Translation):
    faq = models.ForeignKey(Faq, on_delete=models.CASCADE, related_name="translations")
    question = models.CharField(max_length=160)
    answer = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["faq", "language"], name="one_faq_translation")
        ]


class ContactMessage(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="messages",
    )
    name = models.CharField(_("name"), max_length=100)
    email = models.EmailField(_("email"))
    subject = models.CharField(_("subject"), max_length=120)
    message = models.TextField(_("message"), max_length=2000)
    is_handled = models.BooleanField("handled", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_handled", "-created_at"])]

    def __str__(self):
        return f"{self.subject} ({self.name})"
