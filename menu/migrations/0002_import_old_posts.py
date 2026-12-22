"""The menu used to be stored as blog posts ("price : 20$" in the body). Copy them over.

Posts with a readable price become published dishes. Anything else is kept as a
hidden draft, so nothing is lost and test entries never reach the public menu.
The old table itself is left alone. On a new database there is nothing to copy.
"""
import re
from decimal import Decimal

from django.db import migrations
from django.utils.text import slugify

PRICE = re.compile(r"price\s*:?\s*\$?\s*(\d+(?:\.\d{1,2})?)\s*\$?", re.IGNORECASE)


def import_posts(apps, schema_editor):
    connection = schema_editor.connection
    if "posts_post" not in connection.introspection.table_names():
        return
    Category = apps.get_model("menu", "Category")
    Dish = apps.get_model("menu", "Dish")
    with connection.cursor() as cursor:
        cursor.execute("SELECT id, title, body, slug, banner FROM posts_post ORDER BY id")
        rows = cursor.fetchall()

    for pk, title, body, slug, banner in rows:
        match = PRICE.search(body)
        if match:
            category, _ = Category.objects.get_or_create(
                slug="signature-rolls", defaults={"name": "Signature rolls"}
            )
        else:
            category, _ = Category.objects.get_or_create(
                slug="unsorted", defaults={"name": "Unsorted", "position": 99}
            )
        new_slug = slugify(slug) or f"dish-{pk}"
        if Dish.objects.filter(slug=new_slug).exists():
            new_slug = f"{new_slug}-{pk}"
        Dish.objects.create(
            name=title,
            slug=new_slug,
            category=category,
            description=PRICE.sub("", body).strip(),
            price=Decimal(match[1]) if match else Decimal("1.00"),
            image="" if banner == "fallback.png" else banner,
            is_published=bool(match),
        )


class Migration(migrations.Migration):

    dependencies = [("menu", "0001_initial")]

    operations = [migrations.RunPython(import_posts, migrations.RunPython.noop)]
