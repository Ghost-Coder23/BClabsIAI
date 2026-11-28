from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0008_agent_execution_events"),
    ]

    operations = [
        migrations.AddField(
            model_name="agentexecution",
            name="execution_mode",
            field=models.CharField(
                choices=[("text", "Text response"), ("browser", "Browser automation")],
                default="text",
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="agentexecution",
            name="tool_plan",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="agentexecution",
            name="tool_results",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
