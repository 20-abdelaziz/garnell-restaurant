"""Answers guests' questions about the menu and the restaurant.

The AI answers when it is set up. Otherwise ``answer_locally`` does a simpler job
with keywords, so the assistant is never a dead button.
"""

import re

from django.db.models import Prefetch
from django.utils.translation import gettext as _

from core.formatting import clock, money
from core.models import Faq, Restaurant
from menu.models import Category, Dish

from .ai import Unavailable, ask_json

MAX_DISHES = 4

SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string", "description": "The answer, in plain text."},
        "dishes": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Ids of the dishes the answer recommends, best first. May be empty.",
        },
    },
    "required": ["reply", "dishes"],
    "additionalProperties": False,
}

INSTRUCTIONS = """You are the waiter on the website of {name}, a sushi and poke restaurant.

Help guests choose dishes and answer questions about the restaurant, using only the facts below.
- Answer in the language of the guest's last message.
- Keep it to one to three short sentences of plain text. The page shows each dish you list with
  its picture, price and an Add button, so don't repeat those details.
- List at most {limit} dishes, by id, and only ones marked available.
- You can't place orders, book tables or see anyone's account. Point to the Menu, "Book a table"
  or account page instead.
- The menu has no full allergen list. When someone mentions an allergy, say what the menu shows
  and ask them to check with the restaurant before ordering.
- If a question has nothing to do with food or the restaurant, say kindly what you can help with.

RESTAURANT
{facts}

QUESTIONS AND ANSWERS
{faqs}

MENU
{menu}"""


def _menu_line(dish):
    notes = [
        text
        for flag, text in (
            (dish.is_vegetarian, "vegetarian"),
            (dish.is_spicy, "spicy"),
            (dish.is_raw, "raw fish"),
            (not dish.is_available, "SOLD OUT"),
        )
        if flag
    ]
    return (
        f"- {dish.slug}: {dish.name} ({dish.category.name}), EGP {dish.price}. "
        f"{dish.description} [{', '.join(notes) or 'no special notes'}]"
    )


def _dishes():
    return list(
        Dish.objects.filter(is_published=True)
        .prefetch_related("translations", Prefetch("category", Category.objects.translated()))
        .order_by("category__position", "name")
    )


def _prompt(dishes, restaurant):
    facts = (
        f"Address: {restaurant.address}. Phone: {restaurant.phone}. Email: {restaurant.email}.\n"
        f"Open daily {restaurant.opens:%H:%M} to {restaurant.closes:%H:%M}, "
        f"last table at {restaurant.last_seating:%H:%M}.\n"
        f"A table is kept for {restaurant.seating_minutes} minutes. "
        f"Online booking for up to {restaurant.max_party} guests.\n"
        f"Prices are in Egyptian pounds (EGP). Delivery {restaurant.delivery_fee}, "
        f"free from {restaurant.free_delivery_from}."
    )
    faqs = "\n".join(
        f"- {f.question} {f.filled_answer}" for f in Faq.objects.filter(is_published=True)
    )
    return INSTRUCTIONS.format(
        name=restaurant.name,
        limit=MAX_DISHES,
        facts=facts,
        faqs=faqs,
        menu="\n".join(map(_menu_line, dishes)),
    )


def answer(question, history=()):
    """Returns (reply, dishes, by_ai)."""
    dishes, restaurant = _dishes(), Restaurant.load()
    messages = [
        message
        for asked, replied in history
        for message in (
            {"role": "user", "content": asked},
            {"role": "assistant", "content": replied},
        )
    ]
    messages.append({"role": "user", "content": question})
    try:
        data = ask_json(_prompt(dishes, restaurant), messages, SCHEMA)
    except Unavailable:
        return *answer_locally(question, dishes, restaurant), False
    # Never trust ids from a model: keep only dishes that exist and can be ordered.
    by_slug = {d.slug: d for d in dishes if d.is_available}
    picked = [by_slug[slug] for slug in dict.fromkeys(map(str, data["dishes"])) if slug in by_slug]
    return str(data["reply"]), picked[:MAX_DISHES], True


# --- Without the AI ---------------------------------------------------------

WORDS = {
    "vegetarian": "vegetarian vegan veggie meatless نباتي نباتية نباتى végétarien végétarienne "
    "végétal vegetariano vegetariana vegano",
    "spicy": "spicy hot chilli chili حار حارة حراق سبايسي épicé épicée piquant picante",
    "cooked": "cooked مطبوخ مطبوخة مطهي cuit cuite cocido cocinado",
    "cheap": "cheap cheapest budget رخيص رخيصة ارخص أرخص اقتصادي pas-cher économique barato",
    "hours": "open close opening hours مواعيد مفتوح تفتح تقفل ساعات ouvert ouverture horaires "
    "abierto abren horario",
    "delivery": "delivery deliver shipping توصيل دليفري التوصيل livraison livrer entrega envío",
    "booking": "book booking reserve reservation table حجز احجز طاولة ترابيزة réserver "
    "réservation reservar reserva mesa",
}
TOPICS = {word: topic for topic, words in WORDS.items() for word in words.split()}
# "Under 20" leaves out a dish of exactly 20; "20" or "up to 20" keeps it.
BELOW = {"under", "below", "less", "than", "أقل", "اقل", "بأقل", "باقل", "تحت", "moins", "menos"}
# Too common in questions to say anything about a dish.
IGNORED = {
    "the",
    "and",
    "with",
    "for",
    "what",
    "which",
    "have",
    "you",
    "your",
    "something",
    "want",
    "like",
    "can",
    "are",
    "any",
    "dish",
    "dishes",
    "food",
    "عايز",
    "اكل",
    "أكل",
    "حاجة",
    "ممكن",
    "عندكم",
    "فيه",
    "ايه",
    "عن",
    "من",
    "في",
    "على",
    "les",
    "des",
    "une",
    "avec",
    "pour",
    "que",
    "quoi",
    "avez",
    "vous",
    "plat",
    "plats",
    "los",
    "las",
    "una",
    "con",
    "para",
    "tienen",
    "algo",
    "plato",
    "platos",
    "quiero",
}


def _words(text):
    words = set(re.findall(r"[^\W_]+", text.lower()))
    # "السلمون" (the salmon) should also match "سلمون".
    return words | {w[2:] for w in words if w.startswith("ال") and len(w) > 4}


def answer_locally(question, dishes, restaurant):
    """Returns (reply, dishes) by matching words against topics and dish texts."""
    words = _words(question)
    topics = {TOPICS[w] for w in words if w in TOPICS}
    if "hours" in topics:
        return (
            _("We're open every day from %(opens)s to %(closes)s.")
            % {"opens": clock(restaurant.opens), "closes": clock(restaurant.closes)},
            [],
        )
    if "delivery" in topics:
        return (
            _("Delivery is %(fee)s, and free from %(free)s.")
            % {
                "fee": money(restaurant.delivery_fee),
                "free": money(restaurant.free_delivery_from),
            },
            [],
        )
    if "booking" in topics:
        return _("You can pick a day and see the free tables on the booking page."), []

    choice = [d for d in dishes if d.is_available]
    if "vegetarian" in topics:
        choice = [d for d in choice if d.is_vegetarian]
    if "spicy" in topics:
        choice = [d for d in choice if d.is_spicy]
    if "cooked" in topics:
        choice = [d for d in choice if not d.is_raw]
    limit = next((int(w) for w in words if w.isdecimal() and 0 < int(w) < 100_000), None)
    if limit:
        below = words & BELOW
        choice = [d for d in choice if d.price < limit or (d.price == limit and not below)]

    wanted = {w for w in words if len(w) > 2 and w not in IGNORED and w not in TOPICS}
    scores = {}
    for dish in choice:
        names, details = {dish.name, dish.category.name}, {dish.description}
        for row in dish.translations.all():
            names.add(row.name)
            details.add(row.description)
        scores[dish.pk] = 3 * len(wanted & _words(" ".join(names))) + len(
            wanted & _words(" ".join(details))
        )
    matched = [d for d in choice if scores[d.pk]]
    if matched:
        choice = sorted(matched, key=lambda d: -scores[d.pk])
    elif not topics and not limit:
        return _(
            "I can help you pick a dish. Try an ingredient, a price, “vegetarian” or “spicy”."
        ), []
    if "cheap" in topics:
        choice = sorted(choice, key=lambda d: d.price)
    if not choice:
        return _("Nothing on the menu matches all of that. Try asking for less at once."), []
    return _("These could be a good fit:"), choice[:MAX_DISHES]
