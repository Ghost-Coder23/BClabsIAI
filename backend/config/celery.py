import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("bclabsiai")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "recover-stale-ai-executions-every-minute": {
        "task": "core.tasks.recover_stale_agent_executions",
        "schedule": 60.0,
    },
    "recover-stale-development-work-items-every-minute": {
        "task": "core.tasks.recover_stale_development_work_items",
        "schedule": 60.0,
    },
    "sync-client-billing-statuses-hourly": {
        "task": "core.tasks.sync_billing_statuses",
        "schedule": 3600.0,
    },
}
