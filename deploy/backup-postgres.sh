#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env.production"
COMPOSE_FILE="$REPO_ROOT/docker-compose.production.yml"
BACKUP_DIR="${BACKUP_DIR:-$REPO_ROOT/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE. Create it from .env.production.example first." >&2
  exit 1
fi
if [[ ! "$RETENTION_DAYS" =~ ^[0-9]+$ ]] || (( RETENTION_DAYS < 1 )); then
  echo "BACKUP_RETENTION_DAYS must be a positive integer." >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
destination="$BACKUP_DIR/bclabsiai-$timestamp.dump"
temporary="$destination.tmp"
trap 'rm -f "$temporary"' EXIT

compose=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
"${compose[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$temporary"

if [[ ! -s "$temporary" ]]; then
  echo "Backup archive is empty; refusing to keep it." >&2
  exit 1
fi

"${compose[@]}" exec -T db pg_restore --list < "$temporary" >/dev/null
mv "$temporary" "$destination"
chmod 600 "$destination"
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'bclabsiai-*.dump' -mtime "+$RETENTION_DAYS" -delete

echo "Verified PostgreSQL backup created: $destination"
echo "Copy this file to encrypted off-host storage; this local copy alone is not disaster recovery."
