from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from core.formatting import day
from core.models import Restaurant
from core.validators import phone_validator

from .availability import bookable_dates, slots_for
from .models import Reservation


class ReservationForm(forms.ModelForm):
    phone = forms.CharField(
        label=_("Phone"),
        max_length=20,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )

    class Meta:
        model = Reservation
        fields = ["date", "guests", "time", "name", "email", "phone", "notes"]
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "time": forms.HiddenInput,
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "notes": forms.TextInput(attrs={"placeholder": _("Birthday, high chair, allergies…")}),
        }
        labels = {"notes": _("Notes (optional)")}
        error_messages = {"time": {"required": _("Pick a time.")}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        first, last = bookable_dates()
        self.fields["date"].widget.attrs.update(min=first.isoformat(), max=last.isoformat())
        top = Restaurant.load().max_party
        self.fields["guests"] = forms.TypedChoiceField(
            label=_("Guests"),
            coerce=int,
            choices=[
                (n, ngettext("%(n)s guest", "%(n)s guests", n) % {"n": n})
                for n in range(1, top + 1)
            ],
        )

    def clean_date(self):
        date = self.cleaned_data["date"]
        first, last = bookable_dates()
        if date < first:
            raise forms.ValidationError(_("That date has already passed."))
        if date > last:
            raise forms.ValidationError(_("We take bookings up to %(date)s.") % {"date": day(last)})
        return date

    def clean(self):
        data = super().clean()
        date, time, guests = data.get("date"), data.get("time"), data.get("guests")
        if date and time and guests:
            slot = next((s for s in slots_for(date, guests) if s["time"] == time), None)
            if slot is None:
                self.add_error("time", _("Pick one of the listed times."))
            elif not slot["available"]:
                self.add_error("time", _("That time is no longer available for your party."))
        return data


class SlotQueryForm(forms.Form):
    date = forms.DateField()
    guests = forms.IntegerField(min_value=1)

    def clean_guests(self):
        guests = self.cleaned_data["guests"]
        if guests > Restaurant.load().max_party:
            raise forms.ValidationError(_("That's more than we can book online."))
        return guests


class LookupForm(forms.Form):
    code = forms.CharField(max_length=12, label=_("Booking code"))
    email = forms.EmailField(label=_("Email"))
