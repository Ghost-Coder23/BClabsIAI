from django.db import connection
from django.http import JsonResponse
from django.utils import timezone


def health(request):
    database_status = "ok"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        database_status = "unavailable"

    overall_status = "ok" if database_status == "ok" else "degraded"
    return JsonResponse(
        {
            "status": overall_status,
            "service": "bc-labs-ai-api",
            "database": database_status,
            "timestamp": timezone.now().isoformat(),
        },
        status=200 if overall_status == "ok" else 503,
    )
