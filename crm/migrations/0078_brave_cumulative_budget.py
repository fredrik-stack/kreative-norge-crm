"""Widen the key before accepting seats above PostgreSQL smallint's maximum."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("crm", "0077_import_global_model_cap")]

    operations = [
        migrations.AlterField(
            model_name="bravetrialreservation",
            name="id",
            field=models.PositiveIntegerField(primary_key=True, serialize=False),
        ),
        migrations.RemoveConstraint(
            model_name="bravetrialreservation",
            name="brave_trial_limit",
        ),
        migrations.AddConstraint(
            model_name="bravetrialreservation",
            constraint=models.CheckConstraint(
                condition=models.Q(id__gte=1, id__lte=50_000), name="brave_trial_limit",
            ),
        ),
    ]
