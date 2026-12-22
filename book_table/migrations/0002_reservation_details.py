import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import book_table.models


def give_codes(apps, schema_editor):
    """Existing bookings each need their own code before the column can be unique."""
    Reservation = apps.get_model("book_table", "Reservation")
    for reservation in Reservation.objects.all():
        reservation.code = book_table.models.generate_code()
        reservation.save(update_fields=["code"])


class Migration(migrations.Migration):

    dependencies = [
        ("book_table", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(name="reservation", options={"ordering": ["-date", "-time"]}),
        migrations.AddField("reservation", "code", models.CharField(max_length=12, null=True)),
        migrations.RunPython(give_codes, migrations.RunPython.noop),
        migrations.AlterField(
            "reservation",
            "code",
            models.CharField(
                default=book_table.models.generate_code, editable=False, max_length=12, unique=True
            ),
        ),
        migrations.AddField(
            "reservation",
            "user",
            models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reservations",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField("reservation", "phone", models.CharField(blank=True, max_length=20)),
        migrations.AddField("reservation", "notes", models.CharField(blank=True, max_length=300)),
        migrations.AddField(
            "reservation",
            "status",
            models.CharField(
                choices=[("confirmed", "Confirmed"), ("cancelled", "Cancelled")],
                default="confirmed",
                max_length=10,
            ),
        ),
        migrations.AddField(
            "reservation",
            "created_at",
            models.DateTimeField(default=django.utils.timezone.now, editable=False),
        ),
        migrations.AlterField("reservation", "date", models.DateField(db_index=True)),
        migrations.AlterField(
            "reservation",
            "guests",
            models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)]),
        ),
    ]
