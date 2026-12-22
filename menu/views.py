from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core.http import safe_next, wants_json
from orders.models import Order
from orders.recommendations import bought_together
from security.throttle import rate_limit

from .forms import ReviewForm
from .models import Category, Dish, Favourite, Review

SORTS = {
    "": (gettext_lazy("Menu order"), ["category__position", "name"]),
    "price": (gettext_lazy("Price: low to high"), ["price", "name"]),
    "-price": (gettext_lazy("Price: high to low"), ["-price", "name"]),
    "rating": (gettext_lazy("Top rated"), [F("rating").desc(nulls_last=True), "name"]),
}
DIETS = {
    "vegetarian": (gettext_lazy("Vegetarian"), Q(is_vegetarian=True)),
    "cooked": (gettext_lazy("No raw fish"), Q(is_raw=False)),
    "mild": (gettext_lazy("Not spicy"), Q(is_spicy=False)),
}


def dish_list(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    diets = [d for d in request.GET.getlist("diet") if d in DIETS]
    sort = request.GET.get("sort", "")
    if sort not in SORTS:
        sort = ""

    dishes = Dish.objects.on_menu().with_favourites(request.user)
    if query:
        dishes = dishes.search(query)
    if category:
        dishes = dishes.filter(category__slug=category)
    for diet in diets:
        dishes = dishes.filter(DIETS[diet][1])
    dishes = dishes.order_by(*SORTS[sort][1])

    context = {
        "dishes": dishes,
        "categories": Category.objects.with_dishes(),
        "query": query,
        "category": category,
        "diets": diets,
        "sort": sort,
        "sort_options": [(key, label) for key, (label, _) in SORTS.items()],
        "diet_options": [(key, label) for key, (label, _) in DIETS.items()],
    }
    # The live filter only needs the results, not the whole page.
    template = "menu/_results.html" if request.headers.get("X-Partial") else "menu/list.html"
    response = render(request, template, context)
    response["Vary"] = "X-Partial, Cookie"
    return response


def _can_review(user, dish):
    """Only customers who actually received the dish may review it."""
    return (
        user.is_authenticated
        and Order.objects.filter(
            user=user, status=Order.Status.COMPLETED, items__dish=dish
        ).exists()
    )


def _dish_context(request, dish, form=None):
    can_review = _can_review(request.user, dish)
    if can_review and form is None:
        form = ReviewForm(instance=Review.objects.filter(dish=dish, user=request.user).first())
    others = Dish.objects.on_menu().with_favourites(request.user).exclude(pk=dish.pk)
    paired = bought_together([dish.pk])
    if paired:
        together = sorted(others.filter(pk__in=paired), key=lambda d: paired.index(d.pk))
    else:
        together = []
    return {
        "dish": dish,
        "reviews": dish.reviews.select_related("user"),
        "together": together,
        "related": others.filter(category=dish.category)[:4],
        "can_review": can_review,
        "form": form,
    }


def _get_dish(request, slug):
    return get_object_or_404(
        Dish.objects.on_menu().with_favourites(request.user), slug__iexact=slug
    )


def dish_detail(request, slug):
    dish = _get_dish(request, slug)
    return render(request, "menu/detail.html", _dish_context(request, dish))


@login_required
@require_POST
@rate_limit("review", 20, 3600)
def review(request, slug):
    dish = _get_dish(request, slug)
    if not _can_review(request.user, dish):
        messages.error(request, _("You can review a dish once an order with it is completed."))
        return redirect(dish)
    existing = Review.objects.filter(dish=dish, user=request.user).first()
    form = ReviewForm(request.POST, instance=existing or Review(dish=dish, user=request.user))
    if form.is_valid():
        form.save()
        messages.success(request, _("Your review is published."))
        return redirect(dish)
    return render(request, "menu/detail.html", _dish_context(request, dish, form), status=422)


@require_POST
def toggle_favourite(request, slug):
    if not request.user.is_authenticated:
        if wants_json(request):
            return JsonResponse({"error": _("Log in to save favourites.")}, status=401)
        return redirect("users:login")
    dish = _get_dish(request, slug)
    favourite, created = Favourite.objects.get_or_create(user=request.user, dish=dish)
    if not created:
        favourite.delete()
    if wants_json(request):
        return JsonResponse({"favourite": created})
    return redirect(safe_next(request, dish.get_absolute_url()))
