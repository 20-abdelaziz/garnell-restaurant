"""Dishes that people order together, learned from past orders."""

from django.core.cache import cache
from django.db.models import Count

from .models import Order, OrderItem

MIN_ORDERS = 2
CACHE_SECONDS = 600


def bought_together(dish_ids, limit=4):
    """Ids of dishes most often in the same order as any of ``dish_ids``, best first."""
    if not dish_ids:
        return []
    key = "together:" + "-".join(str(pk) for pk in sorted(dish_ids))
    ids = cache.get(key)
    if ids is None:
        baskets = OrderItem.objects.filter(dish__in=dish_ids).values("order")
        ids = list(
            OrderItem.objects.filter(
                order__in=baskets, dish__is_published=True, dish__is_available=True
            )
            .exclude(order__status=Order.Status.CANCELLED)
            .exclude(dish__in=dish_ids)
            .values("dish")
            .annotate(orders=Count("order", distinct=True))
            .filter(orders__gte=MIN_ORDERS)
            .order_by("-orders", "dish")
            .values_list("dish", flat=True)[:limit]
        )
        cache.set(key, ids, CACHE_SECONDS)
    return ids
