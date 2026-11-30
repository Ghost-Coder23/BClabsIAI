from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_development_preapproval_validation"),
        ("core", "0011_browser_profiles"),
    ]

    operations = [
        migrations.AddField(
            model_name="project",
            name="monthly_budget_usd",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
        ),
        migrations.CreateModel(
            name="BudgetPolicy",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("monthly_budget_usd", models.DecimalField(decimal_places=2, default=10, max_digits=12)),
                ("execution_reserve_usd", models.DecimalField(decimal_places=4, default=0.5, max_digits=12)),
                ("max_output_tokens", models.PositiveIntegerField(default=1000)),
                ("block_unpriced_models", models.BooleanField(default=True)),
                ("enabled", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="BudgetReservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reserved_amount_usd", models.DecimalField(decimal_places=4, max_digits=12)),
                ("actual_cost_usd", models.DecimalField(blank=True, decimal_places=8, max_digits=14, null=True)),
                ("status", models.CharField(choices=[("active", "Reserved"), ("settled", "Settled"), ("unknown", "Cost unavailable"), ("released", "Released")], default="active", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("settled_at", models.DateTimeField(blank=True, null=True)),
                ("execution", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="budget_reservation", to="core.agentexecution")),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="budget_reservations", to="core.project")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddIndex(
            model_name="budgetreservation",
            index=models.Index(fields=["project", "status", "created_at"], name="budget_res_project_status_idx"),
        ),
    ]
