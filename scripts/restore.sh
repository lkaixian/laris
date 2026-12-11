#!/bin/bash
# Put the database back to a saved dump (Docker Compose install). This REPLACES the current data.
#   ./scripts/restore.sh backups/laris-<time>.sql.gz        lists what it will do and asks you to type "restore"
#   ./scripts/restore.sh --list                              shows the dumps with size and date
# Before touching anything it saves the data as it is now to backups/laris-before-restore-<time>.sql.gz,
# so a wrong choice can be undone by restoring that file. Nothing is deleted from backups/.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--list" ] || [ $# -eq 0 ]; then
  ls -lh --time-style=long-iso backups/*.sql.gz 2>/dev/null | awk '{print $6, $7, $5, $8}' || echo "no dumps in backups/"
  [ $# -eq 0 ] && echo "usage: $0 backups/<dump>.sql.gz" >&2 && exit 1
  exit 0
fi

dump="$1"
[ -f "$dump" ] || { echo "no such file: $dump" >&2; exit 1; }
gzip -t "$dump" || { echo "$dump is not a complete gzip file; it will not be used" >&2; exit 1; }
docker compose ps --status running --services 2>/dev/null | grep -qx db || { echo "the database container is not running: docker compose up -d db" >&2; exit 1; }

echo "This will replace ALL current data with $dump."
echo "The app and the backup job are stopped for the restore, and started again afterwards."
read -r -p 'Type "restore" to go on: ' answer
[ "$answer" = "restore" ] || { echo "cancelled, nothing changed"; exit 1; }

safety="backups/laris-before-restore-$(date +%Y%m%d-%H%M%S).sql.gz"
docker compose exec -T db pg_dump -U laris --no-owner --no-privileges laris | gzip > "$safety.part"
mv "$safety.part" "$safety"
echo "== current data saved to $safety"

docker compose stop app backup
docker compose exec -T db dropdb -U laris laris
docker compose exec -T db createdb -U laris laris
if gunzip -c "$dump" | docker compose exec -T db psql -U laris -d laris -v ON_ERROR_STOP=1 -1 -q; then
  docker compose up -d
  echo "== restored from $dump. The app is starting; check /ready in a minute."
else
  echo "== the restore FAILED and the database is now empty or partial. Put the old data back with:" >&2
  echo "   $0 $safety" >&2
  exit 1
fi
