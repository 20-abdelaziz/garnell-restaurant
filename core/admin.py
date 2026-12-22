from django.contrib import admin

from .models import ContactMessage, Faq, FaqTranslation, Restaurant


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Contact", {"fields": ["name", "address", "phone", "email"]}),
        ("Hours", {"fields": [("opens", "last_seating", "closes")]}),
        (
            "Booking",
            {
                "fields": [
                    ("seats", "max_party"),
                    ("slot_minutes", "seating_minutes"),
                    ("booking_window_days", "booking_notice_minutes"),
                ]
            },
        ),
        ("Delivery", {"fields": [("delivery_fee", "free_delivery_from")]}),
    ]

    def has_add_permission(self, request):
        return not Restaurant.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class FaqTranslationInline(admin.StackedInline):
    model = FaqTranslation
    extra = 0


@admin.register(Faq)
class FaqAdmin(admin.ModelAdmin):
    list_display = ["question", "position", "is_published"]
    list_editable = ["position", "is_published"]
    inlines = [FaqTranslationInline]


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["subject", "name", "email", "is_handled", "created_at"]
    list_filter = ["is_handled"]
    list_editable = ["is_handled"]
    search_fields = ["subject", "name", "email", "message"]
    readonly_fields = ["user", "created_at"]
