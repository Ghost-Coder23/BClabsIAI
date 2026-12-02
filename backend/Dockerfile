FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    HOME=/home/app

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install --with-deps chromium

COPY . .
RUN python manage.py collectstatic --noinput
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid 10001 --home-dir /home/app --create-home app \
    && mkdir -p /app/browser_evidence /app/browser_data /ms-playwright \
    && chown -R 10001:10001 /app /ms-playwright /home/app

USER 10001:10001

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py shell -c \"import os; from django.contrib.auth import get_user_model; U=get_user_model(); u=os.getenv('BOOTSTRAP_ADMIN_USERNAME'); p=os.getenv('BOOTSTRAP_ADMIN_PASSWORD'); (U.objects.filter(username=u).exists() or U.objects.create_superuser(username=u, email=os.getenv('BOOTSTRAP_ADMIN_EMAIL', ''), password=p)) if u and p else None\" && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 1 --timeout 120 --access-logfile - --error-logfile -"]
