from django.conf import settings
from django.urls import reverse, translate_url
from django.utils.translation import gettext as _
from django.utils.translation import override

from assistant import ai
from orders.cart import Cart

from .models import Restaurant


def _languages(request):
    """This page's address in every language, for the switcher and search engines."""
    links = []
    for code, name in settings.LANGUAGES:
        if request.resolver_match:
            url = translate_url(request.get_full_path(), code)
        else:  # an error page has no translation, so go home
            with override(code):
                url = reverse("core:home")
        links.append({"code": code, "name": name, "url": url})
    return links


def site(request):
    """Values the shared layout needs on every page."""
    return {
        "restaurant": Restaurant.load(),
        "cart_count": Cart(request).count,
        "languages": _languages(request),
        "ai_on": ai.is_on(),
        "js_text": {
            "failed": _("That didn't work. Please try again."),
            "menuFailed": _("Couldn't update the menu. Please try again."),
            "money": _("EGP %(amount)s"),
            "free": _("Free"),
            "badDate": _("Pick a valid date to see times."),
            "noBookings": _("We don't take bookings for that date."),
            "full": _("No free tables that day for your group. Try another date."),
            "slotsFailed": _("Couldn't load times. Check your connection and try again."),
            "add": _("Add"),
            "byAi": _("Written by AI, so it can be wrong. Check allergies with us."),
            "byRules": _("Automatic answer from our menu."),
            "thinking": _("Looking at the menu…"),
        },
    }
