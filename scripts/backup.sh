#!/bin/bash
# Compressed dump of the whole database, then (when BACKUP_REMOTE is set) an encrypted copy off this machine.
# Needs pg_dump and DATABASE_URL. Dumps hold customer names, numbers and supplier prices: they never leave this host unencrypted.
#   ./scripts/backup.sh [dir]        restore with:  gunzip -c laris-<time>.sql.gz | psql "$DATABASE_URL"     (docs/backups.md has the off-site and restore steps)
# Settings (all optional):
#   BACKUP_REMOTE            rclone remote path (r2:bucket/dir) or s3://bucket/dir (aws CLI; BACKUP_S3_ENDPOINT for R2/B2). Unset: local only.
#   BACKUP_AGE_RECIPIENT     age public key (preferred), else BACKUP_GPG_RECIPIENT (gpg key id), else BACKUP_KEY_FILE (openssl AES-256, a file holding a long random passphrase)
#   STORE_DOMAIN             set: every business has its own database (docs/STORES.md), and each gets its own file, store_<id>-<time>.sql.gz
#   BACKUP_KEEP_LOCAL_DAYS   default 90 (the privacy notice says backups go after 90 days: src/privacypage.py)
#   BACKUP_KEEP_REMOTE_DAYS  default 90
# The newest 7 dumps are always kept, whatever their age. Each run writes $dir/.last-run.json for /status (no secrets in it).
set -euo pipefail
umask 077  # a run by hand must not leave a readable dump behind
dir="${1:-backups}"
keep_local="${BACKUP_KEEP_LOCAL_DAYS:-90}"
keep_remote="${BACKUP_KEEP_REMOTE_DAYS:-90}"
remote="${BACKUP_REMOTE:-}"
newest_kept=7
[[ "$keep_local" =~ ^[0-9]+$ && "$keep_remote" =~ ^[0-9]+$ ]] || { echo "BACKUP_KEEP_*_DAYS must be whole numbers" >&2; exit 2; }
mkdir -p "$dir"
marker="$dir/.last-run.json"
started=$(date +%s)
step=start local_ok=false enc_ok=null remote_ok=null size=0 method=none
prev_remote=$(sed -n 's/.*"last_remote_ok_at": *"\([^"]*\)".*/\1/p' "$marker" 2>/dev/null || true)
last_remote_ok="${prev_remote:+\"$prev_remote\"}"; last_remote_ok="${last_remote_ok:-null}"
prev_first=$(sed -n 's/.*"first_remote_ok_at": *"\([^"]*\)".*/\1/p' "$marker" 2>/dev/null || true)
first_remote_ok="${prev_first:+\"$prev_first\"}"; first_remote_ok="${first_remote_ok:-null}"

write_marker() {  # $1 = true|false (whole run), $2 = error text (no secrets, one line)
  local err="${2//[$'\n\r"\\']/ }"
  err="${err:0:200}"
  printf '{"at": "%s", "ok": %s, "step": "%s", "error": %s, "local_ok": %s, "encrypted_ok": %s, "remote_ok": %s, "remote_configured": %s, "last_remote_ok_at": %s, "first_remote_ok_at": %s, "bytes": %s, "seconds": %s, "method": "%s"}\n' \
    "$(date -Iseconds)" "$1" "$step" "$([ -n "$err" ] && echo "\"$err\"" || echo null)" "$local_ok" "$enc_ok" "$remote_ok" "$([ -n "$remote" ] && echo true || echo false)" \
    "$last_remote_ok" "$first_remote_ok" "$size" "$(( $(date +%s) - started ))" "$method" > "$marker.part"
  chmod 644 "$marker.part"  # the app runs as another user and only reads this; no secret is in it
  mv "$marker.part" "$marker"
}
msg=""
trap 'rc=$?; if [ $rc -ne 0 ]; then write_marker false "${msg:-failed at step: $step}"; fi' EXIT

step=dump
# After a power cut everything starts at once and the database needs a moment longer: wait for it instead of reporting a failed backup.
if command -v pg_isready >/dev/null; then for _ in $(seq "${BACKUP_WAIT_TRIES:-60}"); do pg_isready -q -d "${DATABASE_URL_OWNER:-$DATABASE_URL}" && break; sleep 2; done; fi
stamp=$(date +%Y%m%d-%H%M%S)
out="$dir/laris-$stamp.sql.gz"
# $1 = database URL, $2 = file. Written under another name first: a dump that failed half way must not look like a backup.
# Three tries: when all starts at once, LARIS prepares its tables while pg_dump locks them, and PostgreSQL may end pg_dump ("deadlock detected").
dump_to() {
  local n
  for n in 1 2 3; do
    if pg_dump --no-owner --no-privileges "$1" | gzip > "$2.part"; then mv "$2.part" "$2"; return 0; fi
    [ "$n" = 3 ] || sleep "${BACKUP_RETRY_WAIT:-20}"
  done
  return 1
}
dump_to "${DATABASE_URL_OWNER:-$DATABASE_URL}" "$out"
all=("$out")
if [ -n "${STORE_DOMAIN:-}" ]; then
  main="${DATABASE_URL_OWNER:-$DATABASE_URL}"
  stores=$(psql -qAt -c "select datname from pg_database where datname ~ '^store_[0-9a-f]{12}\$' order by 1" "$main" | tr -d '\r')  # fails the run when it cannot ask: a store left out must not look like a backup
  for s in $stores; do
    f="$dir/$s-$stamp.sql.gz"
    dump_to "$(printf '%s' "$main" | sed -E "s#^([a-z]+://[^/]+)/[^/?]*#\1/$s#")" "$f"
    all+=("$f")
  done
fi
local_ok=true
size=$(stat -c %s "$out")

remote_names() { case "$remote" in s3://*) aws s3 ls "${remote%/}/" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} | awk '{print $4}';; *) rclone lsf "$remote" --files-only;; esac; }
remote_put() { case "$remote" in s3://*) aws s3 cp "$1" "${remote%/}/$(basename "$1")" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} --only-show-errors;; *) rclone copyto "$1" "$remote/$(basename "$1")";; esac; }
remote_rm() { case "$remote" in s3://*) aws s3 rm "${remote%/}/$1" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} --only-show-errors;; *) rclone deletefile "$remote/$1";; esac; }
# names look like laris-YYYYmmdd-HHMMSS.sql.gz.<ext>: sorted by name is sorted by time. Delete what is older than the cutoff, but never the newest $newest_kept.
prune_names() { # $1 = days, $2 = which names count (a regex for the end of the name), stdin = names; prints names to delete. Each database counts for itself. Only whole copies count (not .part files); a clock that looks wrong prunes nothing.
  local cutoff today every names n p; cutoff=$(date -d "-$1 days" +%Y%m%d); today=$(date +%Y%m%d)
  every=$(grep -E "^(laris|store_[0-9a-f]{12})-[0-9]{8}-[0-9]{6}$2" | sort || true)
  [ "$today" -ge 20240101 ] || return 0
  day() { local d="${1#*-}"; echo "${d:0:8}"; }
  while read -r n; do [ -n "$n" ] && [ "$(day "$n")" -gt "$today" ] && return 0; done <<< "$every"
  for p in $(sed 's/-.*//' <<< "$every" | sort -u); do
    names=$(grep "^$p-" <<< "$every")
    head -n -"$newest_kept" <<< "$names" | while read -r n; do [ -n "$n" ] && [ "$(day "$n")" -lt "$cutoff" ] && echo "$n"; done || true
  done
}

if [ -n "$remote" ]; then
  if [[ "$remote" == s3://* ]]; then command -v aws >/dev/null || no_tool="BACKUP_REMOTE is an s3:// path but the aws CLI is not installed"
  else command -v rclone >/dev/null || no_tool="BACKUP_REMOTE is set but rclone is not installed (see docs/backups.md)"; fi
  for out in "${all[@]}"; do
  step=encrypt
  enc="$out"
  if [ -n "${BACKUP_AGE_RECIPIENT:-}" ] && command -v age >/dev/null; then
    method=age; enc="$out.age"; age -r "$BACKUP_AGE_RECIPIENT" -o "$enc.part" "$out"
  elif [ -n "${BACKUP_GPG_RECIPIENT:-}" ] && command -v gpg >/dev/null; then
    method=gpg; enc="$out.gpg"; gpg --batch --yes --trust-model always -r "$BACKUP_GPG_RECIPIENT" -o "$enc.part" -e "$out"
  elif [ -n "${BACKUP_KEY_FILE:-}" ] && [ -s "${BACKUP_KEY_FILE}" ] && command -v openssl >/dev/null; then
    method=openssl; enc="$out.enc"; openssl enc -aes-256-cbc -pbkdf2 -salt -pass "file:$BACKUP_KEY_FILE" -in "$out" -out "$enc.part"
  else
    msg="BACKUP_REMOTE is set but no encryption is set up (BACKUP_AGE_RECIPIENT, BACKUP_GPG_RECIPIENT or BACKUP_KEY_FILE). Nothing was uploaded."
    echo "$msg" >&2; exit 3
  fi
  mv "$enc.part" "$enc"
  enc_ok=true
  step=upload
  [ -z "${no_tool:-}" ] || { msg="$no_tool"; echo "$msg" >&2; exit 4; }
  remote_put "$enc"
  rm -f "$enc"  # the plain local dump stays; the encrypted copy existed only to be uploaded
  done
  out="${all[0]}"
  remote_ok=true
  last_remote_ok="\"$(date -Iseconds)\""
  [ "$first_remote_ok" = null ] && first_remote_ok="$last_remote_ok"
  step=remote_prune
  remote_names | prune_names "$keep_remote" '\.sql\.gz\.(age|gpg|enc)$' | while read -r n; do remote_rm "$n"; done
fi

step=local_prune
ls -1 "$dir" | prune_names "$keep_local" '\.sql\.gz$' | while read -r n; do rm -f "$dir/$n"; done
find "$dir" -maxdepth 1 \( -name 'laris-*' -o -name 'store_*' \) \( -name '*.part' -o -name '*.enc' -o -name '*.age' -o -name '*.gpg' \) -mmin +1440 -delete
safety_days=$(( keep_local > 7 ? keep_local : 7 ))  # a safety dump from a recent restore is never deleted within a week
find "$dir" -maxdepth 1 -name 'laris-before-restore-*' -mtime +"$safety_days" -delete
step=done
write_marker true ""
echo "$out"
