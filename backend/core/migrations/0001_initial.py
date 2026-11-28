# Generated for the initial BC Labs AI workforce registry.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Department",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("slug", models.SlugField(max_length=120, unique=True)),
                ("description", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ("sort_order", "name")},
        ),
        migrations.CreateModel(
            name="Agent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("slug", models.SlugField(max_length=140, unique=True)),
                ("role", models.CharField(max_length=120)),
                ("description", models.TextField(blank=True)),
                ("responsibilities", models.JSONField(blank=True, default=list)),
                ("allowed_tools", models.JSONField(blank=True, default=list)),
                ("model_policy", models.CharField(choices=[("smart", "Smart routing"), ("fixed", "Fixed model")], default="smart", max_length=12)),
                ("preferred_model", models.CharField(blank=True, max_length=120)),
                ("autonomy_level", models.CharField(choices=[("restricted", "Restricted"), ("standard", "Standard"), ("approval_required", "Approval required")], default="restricted", max_length=20)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("active", "Active"), ("paused", "Paused"), ("disabled", "Disabled")], default="draft", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("department", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agents", to="core.department")),
            ],
            options={"ordering": ("department__sort_order", "name")},
        ),
    ]
