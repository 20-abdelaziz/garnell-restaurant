import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from menu.models import Dish


class Order(models.Model):
    class Fulfilment(models.TextChoices):
        DELIVERY = "delivery", _("Delivery")
        PICKUP = "pickup", _("Pickup")

    class Payment(models.TextChoices):
        CASH = "cash", _("Cash")
        CARD = "card", _("Card on arrival")

    class Status(models.TextChoices):
        PENDING = "pending", _("Received")
        PREPARING = "preparing", _("Preparing")
        READY = "ready", _("Ready")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    # The only moves staff can make; completed and cancelled are final.
    TRANSITIONS = {
        Status.PENDING: [Status.PREPARING, Status.CANCELLED],
        Status.PREPARING: [Status.READY, Status.CANCELLED],
        Status.READY: [Status.COMPLETED, Status.CANCELLED],
        Status.COMPLETED: [],
        Status.CANCELLED: [],
    }

    code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    name = models.CharField(_("full name"), max_length=100)
    email = models.EmailField(_("email"))
    phone = models.CharField(_("phone"), max_length=20)
    fulfilment = models.CharField(
        max_length=10, choices=Fulfilment.choices, default=Fulfilment.DELIVERY
    )
    address = models.CharField(_("address"), max_length=250, blank=True)
    payment = models.CharField(
        _("payment"), max_length=10, choices=Payment.choices, default=Payment.CASH
    )
    notes = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    subtotal = models.DecimalField(max_digits=9, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(subtotal__gte=0, delivery_fee__gte=0),
                name="order_amounts_not_negative",
            )
        ]

    def __str__(self):
        return f"Order {self.number}"

    def get_absolute_url(self):
        return reverse("orders:detail", args=[self.code])

    @property
    def number(self):
        return f"G-{self.pk:05d}"

    @property
    def total(self):
        return self.subtotal + self.delivery_fee

    @property
    def is_active(self):
        return bool(self.TRANSITIONS[self.status])

    @property
    def can_cancel(self):
        """Customers can cancel until the kitchen starts."""
        return self.status == self.Status.PENDING

    @property
    def next_statuses(self):
        return [self.Status(s) for s in self.TRANSITIONS[self.status]]

    @property
    def steps(self):
        """Progress steps for the tracking page."""
        path = [
            self.Status.PENDING,
            self.Status.PREPARING,
            self.Status.READY,
            self.Status.COMPLETED,
        ]
        reached = path.index(self.status) if self.status in path else -1
        return [
            {"label": s.label, "done": i <= reached, "current": i == reached}
            for i, s in enumerate(path)
        ]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    dish = models.ForeignKey(Dish, on_delete=models.SET_NULL, null=True, related_name="order_items")
    # Copied at checkout so later menu edits never rewrite past orders.
    name = models.CharField(max_length=75)
    price = models.DecimalField(max_digits=7, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="item_quantity_positive"
            )
        ]

    def __str__(self):
        return f"{self.quantity} × {self.name}"

    @property
    def label(self):
        """The dish's translated name, or the name on the receipt if the dish is gone."""
        return self.dish.label if self.dish else self.name

    @property
    def total(self):
        return self.price * self.quantity
