from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Exists, OuterRef, Prefetch, Q
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from core.translation import TranslatedModel, TranslatedQuerySet, Translation


class CategoryQuerySet(TranslatedQuerySet):
    def with_dishes(self):
        """Categories that have something published, with a dish count."""
        # Meta.ordering is ignored once a query aggregates, so order explicitly.
        return (
            self.translated()
            .annotate(dish_count=Count("dishes", filter=Q(dishes__is_published=True)))
            .filter(dish_count__gt=0)
            .order_by("position", "name")
        )


class Category(TranslatedModel):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True)
    position = models.PositiveSmallIntegerField(default=0)

    objects = CategoryQuerySet.as_manager()

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    @property
    def label(self):
        return self.tr("name")


class CategoryTranslation(Translation):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="translations")
    name = models.CharField(max_length=60)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["category", "language"], name="one_category_translation"
            )
        ]


class DishQuerySet(TranslatedQuerySet):
    def on_menu(self):
        return (
            self.filter(is_published=True)
            .translated()
            .prefetch_related(Prefetch("category", Category.objects.translated()))
            .annotate(rating=Avg("reviews__rating"), review_count=Count("reviews"))
            .order_by("category__position", "name")
        )

    def search(self, query):
        """Match the English text and every translation, whatever language the page is in."""
        in_translation = DishTranslation.objects.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )
        in_category = CategoryTranslation.objects.filter(name__icontains=query)
        # Subqueries, not joins: a join per translation would multiply the rows.
        return self.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
            | Q(pk__in=in_translation.values("dish"))
            | Q(category__in=in_category.values("category"))
        )

    def with_favourites(self, user):
        if not user.is_authenticated:
            return self
        mine = Favourite.objects.filter(user=user, dish=OuterRef("pk"))
        return self.annotate(is_favourite=Exists(mine))


class Dish(TranslatedModel):
    name = models.CharField(max_length=75)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="dishes")
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    image = models.ImageField(upload_to="dishes/", blank=True)
    art = models.CharField(
        max_length=40,
        blank=True,
        help_text="Name of a built-in photo, used when no image is uploaded.",
    )
    is_vegetarian = models.BooleanField(default=False)
    is_spicy = models.BooleanField(default=False)
    is_raw = models.BooleanField("contains raw fish", default=False)
    is_featured = models.BooleanField(default=False)
    is_available = models.BooleanField(
        default=True, help_text="Untick when sold out: the dish stays visible but can't be ordered."
    )
    is_published = models.BooleanField(
        default=True, help_text="Untick to hide the dish from the site completely."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = DishQuerySet.as_manager()

    class Meta:
        ordering = ["category__position", "name"]
        verbose_name_plural = "dishes"
        indexes = [models.Index(fields=["is_published", "category"])]
        constraints = [
            models.CheckConstraint(condition=Q(price__gt=0), name="dish_price_is_positive")
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:80] or "dish"
            slug, n = base, 2
            while Dish.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("menu:detail", args=[self.slug])

    @property
    def label(self):
        return self.tr("name")

    @property
    def details(self):
        return self.tr("description")

    @property
    def image_url(self):
        if self.image:
            return self.image.url
        return static(f"image/dishes/{self.art}.webp" if self.art else "image/dishes/maki.svg")

    @property
    def can_order(self):
        return self.is_published and self.is_available


class DishTranslation(Translation):
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name="translations")
    name = models.CharField(max_length=75)
    description = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["dish", "language"], name="one_dish_translation")
        ]


class Review(models.Model):
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews"
    )
    rating = models.PositiveSmallIntegerField(
        _("rating"), validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(_("comment"), max_length=600, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["dish", "user"], name="one_review_per_dish"),
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5), name="rating_between_1_and_5"
            ),
        ]

    def __str__(self):
        return f"{self.rating}/5 for {self.dish}"


class Favourite(models.Model):
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name="favourites")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["dish", "user"], name="one_favourite_per_dish")
        ]

    def __str__(self):
        return f"{self.user} likes {self.dish}"
