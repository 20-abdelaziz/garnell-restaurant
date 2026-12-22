from django.contrib import messages
from django.core.mail import send_mail
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from core.formatting import clock, day
from core.models import Restaurant
from security.access import check_owner
from security.throttle import rate_limit

from .availability import first_open_date, slots_for
from .forms import LookupForm, ReservationForm, SlotQueryForm
from .models import Reservation


@rate_limit("booking", 20, 3600)
def book(request):
    if request.method == "POST":
        # Validation counts seats, so it has to share a transaction with the save.
        with transaction.atomic():
            form = ReservationForm(request.POST)
            if form.is_valid():
                reservation = form.save(commit=False)
                if request.user.is_authenticated:
                    reservation.user = request.user
                reservation.save()
            else:
                reservation = None
        if reservation:
            _send_confirmation(request, reservation)
            messages.success(request, _("Your table is booked."))
            return redirect(reservation)
    else:
        initial = {"date": first_open_date(2), "guests": 2}
        if request.user.is_authenticated:
            initial |= {"name": request.user.get_full_name(), "email": request.user.email}
        form = ReservationForm(initial=initial)

    query = SlotQueryForm({"date": form["date"].value(), "guests": form["guests"].value()})
    slots_list = slots_for(**query.cleaned_data) if query.is_valid() else []
    return render(request, "book_table/book.html", {"form": form, "slots": slots_list})


def _send_confirmation(request, reservation):
    url = request.build_absolute_uri(reservation.get_absolute_url())
    send_mail(
        _("Your table at %(restaurant)s, %(date)s")
        % {"restaurant": Restaurant.load().name, "date": day(reservation.date)},
        _(
            "Hi %(name)s,\n\nYour table is booked.\n\n%(date)s, %(time)s\nGuests: %(guests)s\n"
            "Booking code: %(code)s\nView or cancel: %(url)s\n"
        )
        % {
            "name": reservation.name,
            "date": day(reservation.date),
            "time": clock(reservation.time),
            "guests": reservation.guests,
            "code": reservation.code,
            "url": url,
        },
        None,
        [reservation.email],
        fail_silently=True,
    )


@require_GET
def slots(request):
    """JSON list of seating times for a date and party size."""
    query = SlotQueryForm(request.GET)
    if not query.is_valid():
        return JsonResponse({"errors": query.errors}, status=400)
    return JsonResponse(
        {
            "slots": [
                {
                    "time": f"{s['time']:%H:%M}",
                    "label": clock(s["time"]),
                    "available": s["available"],
                }
                for s in slots_for(**query.cleaned_data)
            ]
        }
    )


@rate_limit("find", 15, 900)
def find(request):
    form = LookupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        match = Reservation.objects.filter(
            code=form.cleaned_data["code"].strip().upper(),
            email__iexact=form.cleaned_data["email"],
        ).first()
        if match:
            return redirect(match)
        form.add_error(None, _("No booking matches that code and email."))
    return render(request, "book_table/find.html", {"form": form})


def detail(request, code):
    reservation = get_object_or_404(Reservation, code=code.upper())
    if response := check_owner(request, reservation):
        return response
    return render(request, "book_table/detail.html", {"reservation": reservation})


@require_POST
def cancel(request, code):
    reservation = get_object_or_404(Reservation, code=code.upper())
    if response := check_owner(request, reservation):
        return response
    if reservation.is_upcoming:
        reservation.status = Reservation.Status.CANCELLED
        reservation.save(update_fields=["status"])
        messages.success(request, _("Your booking is cancelled."))
    else:
        messages.error(request, _("This booking can't be cancelled any more."))
    return redirect(reservation)
