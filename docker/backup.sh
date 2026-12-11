#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p backups
file="backups/app-$(date +%F).sql.gz"
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U app app | gzip > "$file.tmp"
mv "$file.tmp" "$file"
find backups -name 'app-*.sql.gz' -mtime +13 -delete

if [ -n "${BACKUP_REMOTE:-}" ]; then
    rclone copy "$file" "$BACKUP_REMOTE"
fi
