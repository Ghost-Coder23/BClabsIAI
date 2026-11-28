from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0006_ai_usage_routing")]

    operations = [
        migrations.AddField(
            model_name="agentexecution",
            name="recovery_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
    ]
