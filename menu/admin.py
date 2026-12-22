from django.contrib import admin, messages

from assistant.ai import Unavailable
from assistant.translate import translate_dish

from .models import Category, CategoryTranslation, Dish, DishTranslation, Review


class CategoryTranslationInline(admin.TabularInline):
    model = CategoryTranslation
    extra = 0


class DishTranslationInline(admin.StackedInline):
    model = DishTranslation
    extra = 0


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "position"]
    list_editable = ["position"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [CategoryTranslationInline]


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "is_available", "is_featured", "is_published"]
    list_editable = ["price", "is_available", "is_featured", "is_published"]
    list_filter = ["category", "is_published", "is_available", "is_vegetarian", "is_spicy"]
    list_select_related = ["category"]
    search_fields = ["name", "description"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [DishTranslationInline]
    actions = ["translate"]

    @admin.action(description="Fill in missing translations with AI", permissions=["change"])
    def translate(self, request, queryset):
        added = 0
        try:
            for dish in queryset.prefetch_related("translations")[:20]:
                added += translate_dish(dish)
        except Unavailable as reason:
            self.message_user(request, f"The AI service stopped: {reason}.", messages.ERROR)
        self.message_user(request, f"{added} translations added. Please read them before use.")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["dish", "user", "rating", "updated_at"]
    list_filter = ["rating"]
    list_select_related = ["dish", "user"]
    search_fields = ["dish__name", "user__username", "comment"]
