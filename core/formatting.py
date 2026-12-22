"""How prices, times and days are written. Shared by templates, emails and JSON."""

from django.utils.formats import date_format, time_format
from django.utils.translation import gettext as _

from .translation import current_language

CLOCK_12H = {"en", "ar"}


def money(value):
    """A price in Egyptian pounds. Whole pounds are written without decimals."""
    amount = f"{value:,.2f}".removesuffix(".00")
    return _("EGP %(amount)s") % {"amount": amount}


def clock(value):
    return time_format(value, "g:i A" if current_language() in CLOCK_12H else "H:i")


def day(value):
    return date_format(value, "l, F j" if current_language() == "en" else "l j F")
