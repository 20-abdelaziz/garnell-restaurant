from django.core.validators import RegexValidator
from django.utils.translation import gettext_lazy as _

phone_validator = RegexValidator(
    r"^\+?[\d\s().-]{7,20}$", _("Enter a valid phone number, for example +20 100 000 0000.")
)
