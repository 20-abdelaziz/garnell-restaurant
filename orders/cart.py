from decimal import Decimal

from core.models import Restaurant
from menu.models import Dish

SESSION_KEY = "cart"
MAX_QUANTITY = 20


def delivery_fee(subtotal, fulfilment):
    restaurant = Restaurant.load()
    if fulfilment != "delivery" or subtotal >= restaurant.free_delivery_from:
        return Decimal("0.00")
    return restaurant.delivery_fee


class Cart:
    """Session cart: stores only ids and quantities, prices always come from the database."""

    def __init__(self, request):
        self.session = request.session
        self.data = dict(self.session.get(SESSION_KEY, {}))
        self._lines = None

    def _save(self):
        self.session[SESSION_KEY] = self.data
        self._lines = None

    @property
    def count(self):
        return sum(self.data.values())

    def quantity(self, dish):
        return self.data.get(str(dish.pk), 0)

    def set(self, dish, quantity):
        quantity = max(0, min(quantity, MAX_QUANTITY))
        if quantity:
            self.data[str(dish.pk)] = quantity
        else:
            self.data.pop(str(dish.pk), None)
        self._save()

    def add(self, dish, quantity=1):
        self.set(dish, self.quantity(dish) + quantity)

    def clear(self):
        self.data = {}
        self._save()

    def drop_unavailable(self):
        """Remove dishes that can no longer be ordered and return how many went."""
        valid = {
            str(pk)
            for pk in Dish.objects.filter(
                pk__in=self.data, is_published=True, is_available=True
            ).values_list("pk", flat=True)
        }
        gone = set(self.data) - valid
        if gone:
            for key in gone:
                del self.data[key]
            self._save()
        return len(gone)

    @property
    def lines(self):
        if self._lines is None:
            dishes = Dish.objects.filter(pk__in=self.data).translated().order_by("name")
            self._lines = [
                {"dish": d, "quantity": self.quantity(d), "total": d.price * self.quantity(d)}
                for d in dishes
            ]
        return self._lines

    @property
    def subtotal(self):
        return sum((line["total"] for line in self.lines), Decimal("0.00"))
