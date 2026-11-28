from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_execution_recovery"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AgentExecutionEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(choices=[
                    ("queued", "Queued"),
                    ("awaiting_approval", "Awaiting approval"),
                    ("approved", "Approved"),
                    ("rejected", "Rejected"),
                    ("started", "Started"),
                    ("provider_attempt_failed", "Provider attempt failed"),
                    ("retry_scheduled", "Retry scheduled"),
                    ("recovered", "Recovered"),
                    ("succeeded", "Succeeded"),
                    ("failed", "Failed"),
                ], max_length=40)),
                ("message", models.TextField(blank=True)),
                ("details", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="agent_execution_events", to=settings.AUTH_USER_MODEL)),
                ("execution", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="events", to="core.agentexecution")),
            ],
            options={"ordering": ("created_at", "id")},
        ),
        migrations.AddIndex(
            model_name="agentexecutionevent",
            index=models.Index(fields=["execution", "created_at"], name="exec_event_timeline_idx"),
        ),
    ]
