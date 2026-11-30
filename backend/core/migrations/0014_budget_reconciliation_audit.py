from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0013_budget_request_estimates")]

    operations = [
        migrations.AlterField(
            model_name="agentexecutionevent",
            name="event_type",
            field=models.CharField(
                choices=[
                    ("queued", "Queued"),
                    ("awaiting_approval", "Awaiting approval"),
                    ("approved", "Approved"),
                    ("rejected", "Rejected"),
                    ("started", "Started"),
                    ("tool_completed", "Browser tool completed"),
                    ("tool_failed", "Browser tool failed"),
                    ("provider_attempt_failed", "Provider attempt failed"),
                    ("retry_scheduled", "Retry scheduled"),
                    ("recovered", "Recovered"),
                    ("succeeded", "Succeeded"),
                    ("failed", "Failed"),
                    ("budget_reconciled", "Budget reconciled"),
                ],
                max_length=40,
            ),
        ),
    ]
