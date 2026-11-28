from django.db import migrations


DEPARTMENTS = [
    ("central-orchestration", "Central Orchestration", "Coordinates agent workflows and cross-department execution."),
    ("marketing", "Marketing", "Market research, lead generation, content and campaigns."),
    ("sales", "Sales", "Lead qualification, proposals, follow-ups and conversion."),
    ("client-support", "Client Support", "Existing-client assistance, tickets and service follow-up."),
    ("finance", "Finance", "Billing, subscriptions, payment verification and reporting."),
    ("project-management", "Project Management", "Requirements, planning, delivery coordination and project health."),
    ("software-development", "Software Development", "Architecture, backend, frontend and code review."),
    ("qa-browser-testing", "QA & Browser Testing", "Test planning, browser automation, regression and release evidence."),
    ("devops-infrastructure", "DevOps & Infrastructure", "Deployment, infrastructure, monitoring, backups and security operations."),
    ("technical-operations", "Technical Operations", "Platform health, providers, queues, integrations and incident recovery."),
    ("management-reporting", "Management & Reporting", "Executive reporting, performance analysis and risk monitoring."),
]


def seed_departments(apps, schema_editor):
    Department = apps.get_model("core", "Department")
    for order, (slug, name, description) in enumerate(DEPARTMENTS, start=1):
        Department.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "description": description,
                "sort_order": order,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(seed_departments, migrations.RunPython.noop)]
