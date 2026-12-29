import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("crm", "0071_import_registry_search")]
    operations = [
        migrations.CreateModel(
            name="ImportOfficialLookup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ordinal", models.PositiveIntegerField()),
                ("slot", models.PositiveSmallIntegerField()),
                ("source_key", models.CharField(max_length=64)),
                ("context_key", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("lease_until", models.DateTimeField()),
                ("outcome", models.CharField(default="LEASED", max_length=24)),
                ("proposal", models.JSONField(default=dict)),
                ("run", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="crm.importanalysisrun")),
            ],
            options={
                "indexes": [models.Index(condition=models.Q(outcome="LEASED"), fields=["lease_until"], name="import_official_lease")],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(slot__gte=1, slot__lte=4), name="import_official_page_limit"),
                    models.UniqueConstraint(fields=("run","ordinal","slot"), name="import_official_slot"),
                    models.UniqueConstraint(fields=("run","ordinal","source_key"), name="import_official_source"),
                ],
            },
        ),
    ]
