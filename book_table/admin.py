from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["name", "date", "time", "guests", "status", "code"]
    list_filter = ["status", "date"]
    date_hierarchy = "date"
    search_fields = ["name", "email", "phone", "code"]
    readonly_fields = ["code", "created_at"]
