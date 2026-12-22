"""Translated database content.

Each translatable model has a small ``<Model>Translation`` table with one row
per language. English lives on the model itself and is the fallback, so a dish
without an Arabic row still shows up on the Arabic site.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import get_language


def current_language():
    return (get_language() or settings.LANGUAGE_CODE).split("-")[0]


class TranslatedQuerySet(models.QuerySet):
    def translated(self):
        """Load the current language's rows in one extra query, whatever the row count."""
        language = current_language()
        if language == settings.LANGUAGE_CODE:
            return self
        rows = self.model._meta.get_field("translations").related_model.objects
        return self.prefetch_related(
            models.Prefetch(
                "translations", queryset=rows.filter(language=language), to_attr="current_rows"
            )
        )


class TranslatedModel(models.Model):
    class Meta:
        abstract = True

    def tr(self, field):
        """``field`` in the current language, or in English if it isn't translated."""
        original = getattr(self, field)
        language = current_language()
        if language == settings.LANGUAGE_CODE:
            return original
        if not hasattr(self, "current_rows"):
            self.current_rows = list(self.translations.filter(language=language))
        # A cached instance can hold rows loaded for another language.
        row = next((r for r in self.current_rows if r.language == language), None)
        return getattr(row, field, "") or original


class Translation(models.Model):
    language = models.CharField(max_length=5, choices=settings.LANGUAGES[1:])

    class Meta:
        abstract = True
