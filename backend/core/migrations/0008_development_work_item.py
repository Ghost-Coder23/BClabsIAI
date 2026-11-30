import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_execution_recovery"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DevelopmentWorkItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("task_description", models.TextField()),
                ("base_branch", models.CharField(default="main", max_length=120)),
                ("base_commit_sha", models.CharField(blank=True, max_length=40)),
                ("commit_sha", models.CharField(blank=True, max_length=40)),
                ("status", models.CharField(choices=[
                    ("queued", "Queued"),
                    ("generating", "Generating proposal"),
                    ("proposed", "Awaiting Chairman review"),
                    ("approved", "Approved"),
                    ("applying", "Applying changes"),
                    ("applied", "Committed"),
                    ("rejected", "Rejected"),
                    ("stale", "Repository changed"),
                    ("failed", "Failed"),
                ], default="queued", max_length=16)),
                ("requested_paths", models.JSONField(blank=True, default=list)),
                ("patch_files", models.JSONField(blank=True, default=list)),
                ("summary", models.TextField(blank=True)),
                ("rationale", models.TextField(blank=True)),
                ("diff_text", models.TextField(blank=True)),
                ("provider", models.CharField(blank=True, max_length=80)),
                ("model", models.CharField(blank=True, max_length=160)),
                ("error_message", models.TextField(blank=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("applied_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_development_work_items", to=settings.AUTH_USER_MODEL)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="development_work_items", to="core.project")),
                ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="development_work_items", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
