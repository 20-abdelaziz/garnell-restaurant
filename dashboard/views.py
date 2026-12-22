from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, F, Prefetch, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from book_table.models import Reservation
from core.decorators import staff_only
from core.models import ContactMessage
from menu.models import Dish
from orders.models import Order, OrderItem
from orders.services import change_status

DAYS = 14


@staff_only
def overview(request):
    today = timezone.localdate()
    since = today - timedelta(days=DAYS - 1)
    # A plain range, unlike a filter on the date part, can use the index.
    start = timezone.make_aware(datetime.combine(since, time.min))
    sold = Order.objects.exclude(status=Order.Status.CANCELLED).filter(created_at__gte=start)

    per_day = {
        row["day"]: row
        for row in sold.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(revenue=Sum(F("subtotal") + F("delivery_fee")), orders=Count("pk"))
        .order_by("day")
    }
    days = []
    for offset in range(DAYS):
        day = since + timedelta(days=offset)
        row = per_day.get(day, {})
        days.append(
            {
                "date": day,
                "revenue": row.get("revenue") or Decimal("0"),
                "orders": row.get("orders", 0),
            }
        )
    peak = max(d["revenue"] for d in days)
    for d in days:
        d["height"] = round(float(d["revenue"] / peak * 100), 1) if peak else 0
        d["is_peak"] = bool(peak) and d["revenue"] == peak

    revenue = sum(d["revenue"] for d in days)
    orders = sum(d["orders"] for d in days)
    tonight = Reservation.objects.filter(date=today, status=Reservation.Status.CONFIRMED)
    return render(
        request,
        "dashboard/overview.html",
        {
            "days": days,
            "revenue": revenue,
            "order_total": orders,
            "average": revenue / orders if orders else 0,
            "today": days[-1],
            "active_orders": Order.objects.filter(
                status__in=[s for s, moves in Order.TRANSITIONS.items() if moves]
            )
            .prefetch_related(Prefetch("items__dish", Dish.objects.translated()))
            .order_by("created_at"),
            "tonight": tonight.order_by("time"),
            "guests_today": tonight.aggregate(n=Sum("guests"))["n"] or 0,
            "top_dishes": OrderItem.objects.filter(order__in=sold)
            .values("name")
            .annotate(sold=Sum("quantity"))
            .order_by("-sold", "name")[:5],
            "unread": ContactMessage.objects.filter(is_handled=False).count(),
        },
    )


@staff_only
@require_POST
def set_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    updated = change_status(order.pk, request.POST.get("status", ""))
    if updated:
        messages.success(
            request,
            _("%(number)s: %(status)s")
            % {"number": updated.number, "status": updated.get_status_display()},
        )
    else:
        messages.error(
            request, _("%(number)s can't move to that status.") % {"number": order.number}
        )
    return redirect("dashboard:overview")
