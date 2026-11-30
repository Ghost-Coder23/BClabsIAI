from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0016_finance_subscriptions"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MarketingCampaign",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=180)),
                ("channel", models.CharField(choices=[("email", "Email"), ("whatsapp", "WhatsApp"), ("linkedin", "LinkedIn"), ("facebook", "Facebook"), ("website", "Website"), ("other", "Other")], default="email", max_length=16)),
                ("objective", models.CharField(blank=True, max_length=180)),
                ("audience_criteria", models.JSONField(blank=True, default=dict)),
                ("subject", models.CharField(blank=True, max_length=220)),
                ("message_body", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("scheduled", "Scheduled"), ("active", "Active"), ("paused", "Paused"), ("completed", "Completed"), ("archived", "Archived")], default="draft", max_length=12)),
                ("planned_budget_usd", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("actual_spend_usd", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("starts_at", models.DateTimeField(blank=True, null=True)),
                ("ends_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="owned_marketing_campaigns", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-updated_at", "-created_at")},
        ),
        migrations.CreateModel(
            name="CampaignRecipient",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("selected", "Selected"), ("queued", "Queued"), ("sent", "Sent"), ("delivered", "Delivered"), ("opened", "Opened"), ("clicked", "Clicked"), ("replied", "Replied"), ("bounced", "Bounced"), ("failed", "Failed")], default="selected", max_length=12)),
                ("external_reference", models.CharField(blank=True, max_length=180)),
                ("last_activity_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("campaign", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="recipients", to="core.marketingcampaign")),
                ("client", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="campaign_recipients", to="core.clientaccount")),
                ("lead", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="campaign_recipients", to="core.crmlead")),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
