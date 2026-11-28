# Local Development Setup

## Requirements

- Docker Desktop (or Docker Engine with the Compose plugin)
- Git
- A modern browser

You do not need to install Python, Node.js, PostgreSQL or Redis locally; Docker runs those services.

## 1. Clone the repository

```bash
git clone https://github.com/Ghost-Coder23/BClabsIAI.git
cd BClabsIAI
```

## 2. Create your local environment file

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS / Linux:

```bash
cp .env.example .env
```

The example values are for local development only. Replace them with secure values before any shared or production deployment. The `.env` file is ignored by Git.

## 3. Start the platform

```bash
docker compose up --build
```

The first startup downloads images and installs dependencies, so it may take a few minutes. Django applies database migrations automatically when the backend container starts.

## 4. Open the applications

- Chairman dashboard: http://localhost:3000
- Backend health endpoint: http://localhost:8000/api/health/
- Django admin (after creating a superuser): http://localhost:8000/admin/

A healthy API response should report `"status": "ok"` and `"database": "ok"`.

## 5. Create a Django administrator

In another terminal, from the repository root:

```bash
docker compose exec backend python manage.py createsuperuser
```

## 6. Stop the platform

```bash
docker compose down
```

To stop and remove the local database volume as well (this permanently deletes local database data):

```bash
docker compose down -v
```

## Troubleshooting

- If Docker reports that `.env` is missing, repeat step 2.
- If port 3000 or 8000 is already in use, stop the other process or change the host-side port in `docker-compose.yml`.
- If the dashboard says the API is unavailable, check `docker compose logs backend`.
- Check all service logs with `docker compose logs -f`.
- After changing Python dependencies, rebuild with `docker compose up --build`.

This is a development setup, not a production deployment guide. Production must use strong secrets, `DEBUG=false`, HTTPS, restricted allowed hosts, secure database credentials, backups and a hardened deployment configuration.
