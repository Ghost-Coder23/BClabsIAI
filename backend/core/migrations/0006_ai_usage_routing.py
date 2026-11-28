from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0005_ai_provider_model")]

    operations = [
        migrations.AddField(
            model_name="aimodel",
            name="pricing_status",
            field=models.CharField(
                choices=[("free", "Free"), ("paid", "Paid"), ("unknown", "Unknown")],
                default="unknown",
                max_length=10,
            ),
        ),
        migrations.AddField(model_name="agentexecution", name="routing_reason", field=models.CharField(blank=True, max_length=240)),
        migrations.AddField(model_name="agentexecution", name="prompt_tokens", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="agentexecution", name="completion_tokens", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="agentexecution", name="total_tokens", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="agentexecution", name="usage_reported", field=models.BooleanField(default=False)),
        migrations.AddField(model_name="agentexecution", name="estimated_cost_usd", field=models.DecimalField(blank=True, decimal_places=8, max_digits=14, null=True)),
        migrations.AddField(model_name="agentexecution", name="latency_ms", field=models.PositiveIntegerField(default=0)),
    ]
