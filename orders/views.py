from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core.http import safe_next, wants_json
from core.models import Restaurant
from menu.models import Dish
from security.access import check_owner
from security.throttle import rate_limit

from .cart import Cart, delivery_fee
from .forms import CheckoutForm
from .models import Order
from .recommendations import bought_together
from .services import change_status, place_order, send_order_email


def _drop_unavailable(request, cart):
    if cart.drop_unavailable():
        messages.warning(
            request, _("Some dishes just sold out, so we removed them from your cart.")
        )
        return True
    return False


def cart_detail(request):
    cart = Cart(request)
    _drop_unavailable(request, cart)
    paired = bought_together([line["dish"].pk for line in cart.lines])
    together = Dish.objects.on_menu().with_favourites(request.user).filter(pk__in=paired)
    return render(request, "orders/cart.html", {"cart": cart, "together": together})


@require_POST
def cart_update(request, pk):
    """Add to the cart (action=add) or set an exact quantity (action=set)."""
    dish = get_object_or_404(Dish.objects.translated(), pk=pk, is_published=True)
    cart = Cart(request)
    try:
        quantity = int(request.POST.get("quantity", 1))
    except ValueError:
        quantity = -1
    adding = request.POST.get("action", "add") == "add"

    error = ""
    if quantity < (1 if adding else 0):
        error = _("Enter a valid quantity.")
    elif quantity and not dish.can_order:
        error = _("%(dish)s is sold out right now.") % {"dish": dish.label}
    if error:
        if wants_json(request):
            return JsonResponse({"error": error}, status=400)
        messages.error(request, error)
    else:
        if adding:
            cart.add(dish, quantity)
            message = _("%(dish)s added to your cart.") % {"dish": dish.label}
        else:
            cart.set(dish, quantity)
            message = (
                _("Cart updated.") if quantity else _("%(dish)s removed.") % {"dish": dish.label}
            )
        if wants_json(request):
            return JsonResponse({"count": cart.count, "message": message})
        messages.success(request, message)
    return redirect(safe_next(request, reverse("orders:cart")))


@rate_limit("checkout", 20, 3600)
def checkout(request):
    cart = Cart(request)
    if _drop_unavailable(request, cart) or not cart.count:
        return redirect("orders:cart")

    initial = {}
    if request.user.is_authenticated:
        last = request.user.orders.exclude(phone="").first()
        delivered = request.user.orders.exclude(address="").first()
        initial = {
            "name": request.user.get_full_name(),
            "email": request.user.email,
            "phone": last.phone if last else "",
            "address": delivered.address if delivered else "",
        }
    form = CheckoutForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        order = place_order(form, cart, request.user)
        send_order_email(order, request.build_absolute_uri(order.get_absolute_url()))
        messages.success(
            request, _("Order %(number)s received. Thank you!") % {"number": order.number}
        )
        return redirect(order)

    restaurant = Restaurant.load()
    now = timezone.localtime().time()
    fee = delivery_fee(cart.subtotal, "delivery")
    return render(
        request,
        "orders/checkout.html",
        {
            "form": form,
            "cart": cart,
            "delivery_fee": fee,
            "total_delivery": cart.subtotal + fee,
            "fulfilment": form["fulfilment"].value(),
            "kitchen_open": restaurant.opens <= now < restaurant.closes,
        },
    )


def order_detail(request, code):
    order = get_object_or_404(
        Order.objects.prefetch_related(Prefetch("items__dish", Dish.objects.translated())),
        code=code,
    )
    if response := check_owner(request, order):
        return response
    return render(request, "orders/detail.html", {"order": order})


def order_status(request, code):
    order = get_object_or_404(Order, code=code)
    if response := check_owner(request, order):
        return response
    return JsonResponse({"status": order.status})


@require_POST
def cancel(request, code):
    order = get_object_or_404(Order, code=code)
    if response := check_owner(request, order):
        return response
    done = change_status(order.pk, Order.Status.CANCELLED, allowed_from=[Order.Status.PENDING])
    if done:
        messages.success(request, _("Order %(number)s is cancelled.") % {"number": order.number})
    else:
        messages.error(
            request, _("The kitchen has already started, so this order can't be cancelled.")
        )
    return redirect(order)


@login_required
@require_POST
def reorder(request, code):
    order = get_object_or_404(Order, code=code, user=request.user)
    cart = Cart(request)
    skipped = 0
    for item in order.items.select_related("dish"):
        if item.dish and item.dish.can_order:
            cart.add(item.dish, item.quantity)
        else:
            skipped += 1
    if skipped:
        messages.warning(request, _("Some dishes from that order aren't available today."))
    return redirect("orders:cart")
