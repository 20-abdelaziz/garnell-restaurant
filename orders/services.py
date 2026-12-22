from django.core.mail import send_mail
from django.db import transaction
from django.utils.translation import gettext as _

from core.formatting import money
from core.models import Restaurant

from .cart import delivery_fee
from .models import Order, OrderItem


def place_order(form, cart, user):
    """Turn a valid checkout form and a cart into a stored order."""
    with transaction.atomic():
        order = form.save(commit=False)
        order.user = user if user.is_authenticated else None
        order.subtotal = cart.subtotal
        order.delivery_fee = delivery_fee(order.subtotal, order.fulfilment)
        order.save()
        OrderItem.objects.bulk_create(
            OrderItem(
                order=order,
                dish=line["dish"],
                name=line["dish"].name,
                price=line["dish"].price,
                quantity=line["quantity"],
            )
            for line in cart.lines
        )
    cart.clear()
    return order


def send_order_email(order, url):
    lines = "\n".join(f"{i.quantity} x {i.name}  {money(i.total)}" for i in order.items.all())
    send_mail(
        _("Your %(restaurant)s order %(number)s")
        % {"restaurant": Restaurant.load().name, "number": order.number},
        _(
            "Hi %(name)s,\n\nWe received your order.\n\n%(lines)s\n\n"
            "Total: %(total)s\nFollow it here: %(url)s\n"
        )
        % {"name": order.name, "lines": lines, "total": money(order.total), "url": url},
        None,
        [order.email],
        fail_silently=True,
    )


def change_status(order_pk, new_status, allowed_from=None):
    """Move an order along if the move is legal. Returns the order, or None if it isn't."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_pk)
        if new_status not in Order.TRANSITIONS[order.status]:
            return None
        if allowed_from and order.status not in allowed_from:
            return None
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
    return order
