from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0012_budget_controls")]

    operations = [
        migrations.AddField(
            model_name="budgetreservation",
            name="estimated_usage_usd",
            field=models.DecimalField(decimal_places=8, default=0, max_digits=14),
        ),
    ]
