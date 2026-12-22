"""Works out which seating times still have room.

A party holds its seats for ``seating_minutes``, so a slot is free only if the
room never goes over capacity at any moment while the new party is seated.

For each day we build a minute-by-minute occupancy line with a difference array:
+guests when a party sits down, -guests when it leaves, then a running sum.
That costs O(bookings + minutes in a day) once, and every slot is then a look at
a short slice of the line, however many bookings there are.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from itertools import accumulate

from django.utils import timezone

from core.models import Restaurant

from .models import Reservation

DAY = 24 * 60


def _minutes(value):
    return value.hour * 60 + value.minute


def bookable_dates():
    """First and last date a guest can pick."""
    today = timezone.localdate()
    return today, today + timedelta(days=Restaurant.load().booking_window_days)


def _occupancy(bookings, duration):
    """Seated guests at every minute of the day, from (time, guests) pairs."""
    change = [0] * (DAY + 1)
    for time, guests in bookings:
        start = _minutes(time)
        change[start] += guests
        change[min(start + duration, DAY)] -= guests
    return list(accumulate(change[:DAY]))


def _day_slots(restaurant, date, guests, bookings):
    seated = _occupancy(bookings, restaurant.seating_minutes)
    earliest = timezone.localtime() + timedelta(minutes=restaurant.booking_notice_minutes)
    slots = []
    for start in range(
        _minutes(restaurant.opens), _minutes(restaurant.last_seating) + 1, restaurant.slot_minutes
    ):
        time = restaurant.opens.replace(hour=start // 60, minute=start % 60)
        starts_at = timezone.make_aware(datetime.combine(date, time))
        peak = max(seated[start : start + restaurant.seating_minutes])
        slots.append(
            {
                "time": time,
                "available": starts_at >= earliest and peak + guests <= restaurant.seats,
            }
        )
    return slots


def slots_for(date, guests):
    """Every seating time on ``date`` as {"time": time, "available": bool}."""
    first, last = bookable_dates()
    if not first <= date <= last:
        return []
    bookings = Reservation.objects.filter(
        date=date, status=Reservation.Status.CONFIRMED
    ).values_list("time", "guests")
    return _day_slots(Restaurant.load(), date, guests, bookings)


def first_open_date(guests):
    """The nearest date with a free slot, found with a single query for the whole window."""
    first, last = bookable_dates()
    by_date = defaultdict(list)
    rows = Reservation.objects.filter(
        date__range=(first, last), status=Reservation.Status.CONFIRMED
    ).values_list("date", "time", "guests")
    for date, time, party in rows:
        by_date[date].append((time, party))

    restaurant = Restaurant.load()
    for offset in range((last - first).days + 1):
        date = first + timedelta(days=offset)
        if any(s["available"] for s in _day_slots(restaurant, date, guests, by_date[date])):
            return date
    return first
