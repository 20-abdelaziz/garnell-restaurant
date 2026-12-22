"""Fill the menu with demo dishes. Safe to run again: it never overwrites your edits."""

import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from menu.demo_data import CATEGORIES, DISHES, TRANSLATIONS
from menu.models import Category, CategoryTranslation, Dish, DishTranslation
from orders.cart import delivery_fee
from orders.models import Order, OrderItem


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-orders",
            action="store_true",
            help="Also create two weeks of made-up orders, so the dashboard has something to show.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        categories = [
            Category.objects.get_or_create(slug=slug, defaults={"name": name, "position": i})[0]
            for i, (name, slug) in enumerate(CATEGORIES)
        ]
        added = 0
        for cat, name, price, art, flags, description in DISHES:
            dish, created = Dish.objects.get_or_create(
                name=name,
                defaults={
                    "category": categories[cat],
                    "price": Decimal(price),
                    "art": art,
                    "description": description,
                    "is_vegetarian": "v" in flags,
                    "is_spicy": "s" in flags,
                    "is_raw": "r" in flags,
                    "is_featured": "f" in flags,
                },
            )
            added += created
            if not created and not dish.description:
                # A dish carried over from the old site arrives with just a name,
                # a price and a thumbnail; give it the same details as the rest.
                dish.description, dish.art, dish.image = description, art, ""
                dish.is_vegetarian, dish.is_spicy, dish.is_raw = (f in flags for f in "vsr")
                dish.save()
        translated = self._translate(categories)
        self.stdout.write(
            self.style.SUCCESS(f"Menu ready: {added} dishes, {translated} translations added.")
        )
        if options["with_orders"]:
            self.stdout.write(self.style.SUCCESS(f"{self._orders()} demo orders added."))

    def _translate(self, categories):
        dishes = {d.name: d for d in Dish.objects.filter(name__in=[row[1] for row in DISHES])}
        added = 0
        for language, texts in TRANSLATIONS.items():
            for category, name in zip(categories, texts["categories"], strict=True):
                added += CategoryTranslation.objects.get_or_create(
                    category=category, language=language, defaults={"name": name}
                )[1]
            for row, (name, description) in zip(DISHES, texts["dishes"], strict=True):
                added += DishTranslation.objects.get_or_create(
                    dish=dishes[row[1]],
                    language=language,
                    defaults={"name": name, "description": description},
                )[1]
        return added

    def _orders(self):
        rng = random.Random(7)
        dishes = list(Dish.objects.filter(is_published=True))
        now = timezone.now()
        total = 0
        for days_ago in range(13, -1, -1):
            for _ in range(rng.randint(3, 9)):
                lines = [(d, rng.randint(1, 3)) for d in rng.sample(dishes, rng.randint(1, 4))]
                subtotal = sum(d.price * n for d, n in lines)
                kind = rng.choice(["delivery", "pickup"])
                status = Order.Status.COMPLETED
                if days_ago == 0:
                    status = rng.choice(
                        [Order.Status.PENDING, Order.Status.PREPARING, Order.Status.READY]
                    )
                order = Order.objects.create(
                    name="Demo customer",
                    email="demo@example.com",
                    phone="+20 100 000 0000",
                    fulfilment=kind,
                    address="1 Example Street" if kind == "delivery" else "",
                    status=status,
                    subtotal=subtotal,
                    delivery_fee=delivery_fee(subtotal, kind),
                )
                OrderItem.objects.bulk_create(
                    OrderItem(order=order, dish=d, name=d.name, price=d.price, quantity=n)
                    for d, n in lines
                )
                placed = now - timedelta(days=days_ago, minutes=rng.randint(1, 50))
                Order.objects.filter(pk=order.pk).update(created_at=placed)
                total += 1
        return total
