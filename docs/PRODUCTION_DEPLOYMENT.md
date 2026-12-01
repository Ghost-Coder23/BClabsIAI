# Production Deployment

This repository now includes a separate production Docker Compose stack. The existing `docker-compose.yml` remains the local development setup; it uses Django's development server and Next.js dev mode and must not be exposed to the public internet.

## Production architecture

- PostgreSQL and Redis run on a private Docker network and have persistent volumes. Redis requires a password and is not published to the host.
- Django, Celery worker and Beat run as a dedicated non-root application user under Gunicorn/Celery; the browser-volume initializer prepares persistent Playwright storage with the correct ownership.
- Django uses production security settings and WhiteNoise static-file serving.
- Celery worker and Beat run as separate services.
- Next.js is built as a standalone production image and runs with Node in production mode.
- Only the frontend and API are published to host loopback ports 3000 and 8000. Host Nginx terminates TLS and proxies requests.
- Backend migrations run at backend container startup. Static assets are collected during the backend image build.

## 1. Prepare secrets and environment

Copy `.env.production.example` to `.env.production` on the server. Do not commit this file.

Generate unique values:
- Django secret: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` (run inside a Python environment with Django installed), or generate a long random secret with a trusted password manager.
- PostgreSQL password: `openssl rand -hex 32`.
- Redis password: `openssl rand -hex 32` (hex avoids URL-encoding issues in the Redis connection URL).
- AI encryption key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` (run in an environment with cryptography installed).

Keep `AI_ENCRYPTION_KEY` backed up securely and unchanged after provider keys have been saved. Losing it makes those saved keys unreadable. Rotate any AI provider key previously pasted into a chat before production use.

Set:
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS` to the exact public hostname (no scheme).
- `CSRF_TRUSTED_ORIGINS` and `CORS_ALLOWED_ORIGINS` to the exact HTTPS origin.
- `NEXT_PUBLIC_API_BASE_URL` to the public HTTPS API base, normally `https://app.example.com/api`. This value is embedded at frontend build time.
- PostgreSQL and Redis credentials.
- AI provider key/model and the repository-scoped GitHub token only if those integrations are enabled.
- Leave `BROWSER_ALLOWED_DOMAINS` empty until each production target has been explicitly reviewed.

## 2. Validate and start

From the repository root, after creating `.env.production`:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml config
docker compose --env-file .env.production -f docker-compose.production.yml build
docker compose --env-file .env.production -f docker-compose.production.yml up -d
docker compose --env-file .env.production -f docker-compose.production.yml ps
docker compose --env-file .env.production -f docker-compose.production.yml logs --tail=100 backend worker beat frontend
```

Create the first Chairman/staff account interactively:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml exec backend python manage.py createsuperuser
```

Run Django's deployment checks:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml exec backend python manage.py check --deploy
```

Resolve every warning before opening public access. The production backend health check calls `/api/health/` and verifies database connectivity.

## 3. Host Nginx and TLS

Use `deploy/nginx/bclabsiai.conf` as a starting server block. Replace `app.example.com` with the real hostname and provision valid Let's Encrypt certificates before enabling the HTTPS server block. Nginx proxies:
- `/api/` and `/admin/` to Django on `127.0.0.1:8000`.
- `/static/` to WhiteNoise through Django.
- All other requests to Next.js on `127.0.0.1:3000`.

The proxy must forward `Host` and `X-Forwarded-Proto`. Django's production configuration trusts the forwarded HTTPS scheme, redirects HTTP to HTTPS, uses secure session/CSRF cookies and enables one-year HSTS. HSTS subdomain coverage and browser preload are explicit opt-ins; enable them only after confirming every affected subdomain is HTTPS-ready. Do not expose the container ports directly to the internet.

## 4. Backups and operations

Before real customer data is entered:
- Configure automated PostgreSQL backups off-host and perform a restore test.
- Back up the AI encryption key separately from the database.
- Define retention and access controls for browser profiles/evidence and customer data.
- Monitor container health, disk usage, Celery queue depth, failed tasks and application logs.
- Test recovery from a host loss and database restore.
- Restrict SSH, firewall inbound traffic to the required ports, and keep Docker/OS packages patched.

## Important release limitation

A green CI pipeline confirms automated checks, migrations, frontend build and the Playwright image smoke test. It does not prove this production stack has been deployed, TLS configured, backups restored, or customer workflows accepted. This is a deployment-ready configuration baseline, not a live production certification. The platform also still needs a security review of multi-tenant authorization before client-facing access is enabled.

## 5. PostgreSQL backup

The repository includes `deploy/backup-postgres.sh`. Run it from any directory after production is running and `.env.production` exists:

```bash
BACKUP_DIR=/srv/backups/bclabsiai BACKUP_RETENTION_DAYS=14 bash deploy/backup-postgres.sh
```

The script streams a PostgreSQL custom-format dump from the database container, verifies the archive with `pg_restore --list`, writes it with restrictive file permissions and prunes local backups older than the retention window. It does not stop the application.

A backup on the same VPS is not sufficient. Copy completed dumps to encrypted off-host storage with restricted access. Keep the AI encryption key in a separate secure backup. Schedule the script using a protected systemd timer or cron job and alert on non-zero exit status. Perform a restore rehearsal to a separate database/host before trusting the backup process.
