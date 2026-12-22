from django import forms
from django.utils.translation import gettext_lazy as _

from core.validators import phone_validator

from .models import Order


class CheckoutForm(forms.ModelForm):
    phone = forms.CharField(
        label=_("Phone"),
        max_length=20,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )

    class Meta:
        model = Order
        fields = ["fulfilment", "name", "email", "phone", "address", "payment", "notes"]
        widgets = {
            "fulfilment": forms.RadioSelect,
            "payment": forms.RadioSelect,
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "address": forms.TextInput(attrs={"autocomplete": "street-address"}),
            "notes": forms.TextInput(attrs={"placeholder": _("Allergies, door code…")}),
        }
        labels = {
            "fulfilment": _("How would you like it?"),
            "notes": _("Notes (optional)"),
        }

    def clean(self):
        data = super().clean()
        if data.get("fulfilment") == Order.Fulfilment.PICKUP:
            data["address"] = ""
        elif not data.get("address"):
            self.add_error("address", _("We need an address to deliver to."))
        return data
