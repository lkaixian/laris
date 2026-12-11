#!/bin/bash
# Update a Docker Compose install (for example the Raspberry Pi) to the newest code of its branch, safely.
#   ./scripts/deploy.sh            back up, pull, rebuild, wait until /ready answers
#   ./scripts/deploy.sh --no-backup   skip the dump (only when one was taken minutes ago)
# The database schema and views are re-applied by the app when it starts, so no separate migration step is needed.
# If the new version does not become ready, the script says so and shows how to go back; it never deletes anything.
set -euo pipefail
cd "$(dirname "$0")/.."

backup=1
[ "${1:-}" = "--no-backup" ] && backup=0

command -v docker >/dev/null || { echo "docker is not installed here" >&2; exit 1; }
[ -f .env ] || { echo ".env is missing: copy the example and set POSTGRES_PASSWORD first" >&2; exit 1; }
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "This folder has local changes. Commit or stash them first, or git pull may fail:" >&2
  git status --short --untracked-files=no >&2
  exit 1
fi

before="$(git rev-parse --short HEAD)"
branch="$(git rev-parse --abbrev-ref HEAD)"
echo "== LARIS update: branch $branch, now at $before"

if [ "$backup" = 1 ]; then
  echo "== 1/4 backing up the database"
  if docker compose ps --status running --services 2>/dev/null | grep -qx db; then
    mkdir -p backups
    out="backups/laris-predeploy-$(date +%Y%m%d-%H%M%S).sql.gz"
    docker compose exec -T db pg_dump -U laris --no-owner --no-privileges laris | gzip > "$out.part"
    mv "$out.part" "$out"
    echo "   saved $out"
  else
    echo "   the database is not running, so there is nothing to back up yet"
  fi
fi

echo "== 2/4 pulling the newest code"
git pull --ff-only
after="$(git rev-parse --short HEAD)"
[ "$before" = "$after" ] && echo "   already up to date ($after); rebuilding anyway" || echo "   $before -> $after"

echo "== 3/4 rebuilding and restarting"
docker compose up -d --build

echo "== 4/4 waiting for the app to be ready"
for i in $(seq 1 40); do
  if docker compose exec -T app python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/ready', timeout=5)" >/dev/null 2>&1; then
    echo "   ready after about $((i * 5)) seconds. Now running $after."
    exit 0
  fi
  sleep 5
done

echo "   NOT ready after 200 seconds. Last log lines:" >&2
docker compose logs --tail 40 app >&2 || true
echo "To go back: git checkout $before && docker compose up -d --build   (restore the dump in backups/ only if the data looks wrong; see docs/deploy.md)" >&2
exit 1
