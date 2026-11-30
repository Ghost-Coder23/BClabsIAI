import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0009_development_work_item_events")]

    operations = [
        migrations.AddField(
            model_name="developmentworkitem",
            name="parent_work_item",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="repair_work_items", to="core.developmentworkitem"),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="repair_attempt",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_status",
            field=models.CharField(default="not_started", max_length=20),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_run_id",
            field=models.PositiveBigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_run_url",
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_conclusion",
            field=models.CharField(blank=True, max_length=32),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_summary",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="ci_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
