import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_agentexecution")]

    operations = [
        migrations.CreateModel(
            name="AIProvider",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("slug", models.SlugField(max_length=120, unique=True)),
                ("base_url", models.URLField(max_length=500)),
                ("api_key_encrypted", models.TextField(blank=True)),
                ("key_last_four", models.CharField(blank=True, max_length=4)),
                ("is_active", models.BooleanField(default=True)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ("name",)},
        ),
        migrations.CreateModel(
            name="AIModel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("model_id", models.CharField(max_length=160)),
                ("display_name", models.CharField(blank=True, max_length=160)),
                ("capabilities", models.JSONField(blank=True, default=list)),
                ("context_window", models.PositiveIntegerField(default=0)),
                ("input_cost_per_million", models.DecimalField(decimal_places=6, default=0, max_digits=12)),
                ("output_cost_per_million", models.DecimalField(decimal_places=6, default=0, max_digits=12)),
                ("is_enabled", models.BooleanField(default=True)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("provider", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="models", to="core.aiprovider")),
            ],
            options={"ordering": ("provider__name", "display_name", "model_id")},
        ),
        migrations.AddConstraint(
            model_name="aimodel",
            constraint=models.UniqueConstraint(fields=("provider", "model_id"), name="unique_provider_model_id"),
        ),
    ]
