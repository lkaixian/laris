#!/bin/bash
# Compressed dump of the whole database. Needs pg_dump (replit.nix has the Postgres client) and DATABASE_URL.
# Keep dumps off the app server: they contain customer names, numbers and supplier prices.
#   ./scripts/backup.sh [dir]        restore with:  gunzip -c laris-<time>.sql.gz | psql "$DATABASE_URL"
set -euo pipefail
dir="${1:-backups}"
mkdir -p "$dir"
out="$dir/laris-$(date +%Y%m%d-%H%M%S).sql.gz"
# written under another name first: a dump that failed half way must not look like a backup
pg_dump --no-owner --no-privileges "${DATABASE_URL_OWNER:-$DATABASE_URL}" | gzip > "$out.part"
mv "$out.part" "$out"
# the privacy notice says backups go after 90 days: keep the two in step (src/privacypage.py)
find "$dir" -maxdepth 1 -name 'laris-*.sql.gz*' -mtime +90 -delete
echo "$out"
