#!/bin/bash
# Compressed dump of the whole database, then (when BACKUP_REMOTE is set) an encrypted copy off this machine.
# Needs pg_dump and DATABASE_URL. Dumps hold customer names, numbers and supplier prices: they never leave this host unencrypted.
#   ./scripts/backup.sh [dir]        restore with:  gunzip -c laris-<time>.sql.gz | psql "$DATABASE_URL"     (docs/backups.md has the off-site and restore steps)
# Settings (all optional):
#   BACKUP_REMOTE            rclone remote path (r2:bucket/dir) or s3://bucket/dir (aws CLI; BACKUP_S3_ENDPOINT for R2/B2). Unset: local only.
#   BACKUP_AGE_RECIPIENT     age public key (preferred), else BACKUP_GPG_RECIPIENT (gpg key id), else BACKUP_KEY_FILE (openssl AES-256, a file holding a long random passphrase)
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
out="$dir/laris-$(date +%Y%m%d-%H%M%S).sql.gz"
# written under another name first: a dump that failed half way must not look like a backup
pg_dump --no-owner --no-privileges "${DATABASE_URL_OWNER:-$DATABASE_URL}" | gzip > "$out.part"
mv "$out.part" "$out"
local_ok=true
size=$(stat -c %s "$out")

remote_names() { case "$remote" in s3://*) aws s3 ls "${remote%/}/" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} | awk '{print $4}';; *) rclone lsf "$remote" --files-only;; esac; }
remote_put() { case "$remote" in s3://*) aws s3 cp "$1" "${remote%/}/$(basename "$1")" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} --only-show-errors;; *) rclone copyto "$1" "$remote/$(basename "$1")";; esac; }
remote_rm() { case "$remote" in s3://*) aws s3 rm "${remote%/}/$1" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} --only-show-errors;; *) rclone deletefile "$remote/$1";; esac; }
# names look like laris-YYYYmmdd-HHMMSS.sql.gz.<ext>: sorted by name is sorted by time. Delete what is older than the cutoff, but never the newest $newest_kept.
prune_names() { # $1 = days, $2 = which names count (a regex for the end of the name), stdin = names; prints names to delete. Only whole copies count (not .part files); a clock that looks wrong prunes nothing.
  local cutoff today names n; cutoff=$(date -d "-$1 days" +%Y%m%d); today=$(date +%Y%m%d)
  names=$(grep -E "^laris-[0-9]{8}-[0-9]{6}$2" | sort || true)
  [ "$today" -ge 20240101 ] || return 0
  while read -r n; do [ -n "$n" ] && [ "${n:6:8}" -gt "$today" ] && return 0; done <<< "$names"
  head -n -"$newest_kept" <<< "$names" | while read -r n; do [ -n "$n" ] && [ "${n:6:8}" -lt "$cutoff" ] && echo "$n"; done || true
}

if [ -n "$remote" ]; then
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
  if [[ "$remote" == s3://* ]]; then command -v aws >/dev/null || { msg="BACKUP_REMOTE is an s3:// path but the aws CLI is not installed"; echo "$msg" >&2; exit 4; }
  else command -v rclone >/dev/null || { msg="BACKUP_REMOTE is set but rclone is not installed (see docs/backups.md)"; echo "$msg" >&2; exit 4; }; fi
  remote_put "$enc"
  remote_ok=true
  last_remote_ok="\"$(date -Iseconds)\""
  [ "$first_remote_ok" = null ] && first_remote_ok="$last_remote_ok"
  rm -f "$enc"  # the plain local dump stays; the encrypted copy existed only to be uploaded
  step=remote_prune
  remote_names | prune_names "$keep_remote" '\.sql\.gz\.(age|gpg|enc)$' | while read -r n; do remote_rm "$n"; done
fi

step=local_prune
ls -1 "$dir" | prune_names "$keep_local" '\.sql\.gz$' | while read -r n; do rm -f "$dir/$n"; done
find "$dir" -maxdepth 1 \( -name 'laris-*.part' -o -name 'laris-*.enc' -o -name 'laris-*.age' -o -name 'laris-*.gpg' \) -mmin +1440 -delete
safety_days=$(( keep_local > 7 ? keep_local : 7 ))  # a safety dump from a recent restore is never deleted within a week
find "$dir" -maxdepth 1 -name 'laris-before-restore-*' -mtime +"$safety_days" -delete
step=done
write_marker true ""
echo "$out"
