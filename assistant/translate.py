"""Fills in missing dish translations with AI. Started by staff in the admin."""

from django.conf import settings

from menu.models import DishTranslation

from .ai import ask_json

SYSTEM = """You translate the menu of a sushi restaurant from English.
Write short, natural menu language, the way a good local restaurant would. Keep names guests know
in any language (nigiri, ramen, poke, mochi), written in the target script. Add nothing that is
not in the English text."""


def _schema(languages):
    text = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "description": {"type": "string"}},
        "required": ["name", "description"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": dict.fromkeys(languages, text),
        "required": list(languages),
        "additionalProperties": False,
    }


def translate_dish(dish):
    """Create the languages this dish lacks. Existing translations are never touched."""
    have = {row.language for row in dish.translations.all()}
    missing = {code: name for code, name in settings.LANGUAGES[1:] if code not in have}
    if not missing:
        return 0
    request = (
        f"Languages: {', '.join(f'{code} ({name})' for code, name in missing.items())}\n"
        f"Name: {dish.name}\nDescription: {dish.description}"
    )
    data = ask_json(SYSTEM, [{"role": "user", "content": request}], _schema(missing))
    DishTranslation.objects.bulk_create(
        DishTranslation(
            dish=dish,
            language=code,
            name=data[code]["name"][:75],
            description=data[code]["description"],
        )
        for code in missing
    )
    return len(missing)
