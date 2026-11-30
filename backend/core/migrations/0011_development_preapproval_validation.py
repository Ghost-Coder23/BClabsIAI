import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0010_development_ci_monitoring"), ("core", "0011_browser_profiles")]

    operations = [
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_status",
            field=models.CharField(default="not_started", max_length=20),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_branch",
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_commit_sha",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_run_id",
            field=models.PositiveBigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_run_url",
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_summary",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="developmentworkitem",
            name="validation_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
