from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ["dish", "name", "price", "quantity"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    # Status is changed from the dashboard, which enforces the legal steps.
    list_display = ["number", "name", "fulfilment", "status", "total", "created_at"]
    list_filter = ["status", "fulfilment", "created_at"]
    search_fields = ["name", "email", "phone"]
    readonly_fields = [
        "code",
        "user",
        "status",
        "subtotal",
        "delivery_fee",
        "created_at",
        "updated_at",
    ]
    inlines = [OrderItemInline]

    def has_add_permission(self, request):
        return False
