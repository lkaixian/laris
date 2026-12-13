#!/bin/bash
# Monthly proof that the off-site copy really restores: fetch the newest remote copy, decrypt it, load it into a scratch database,
# compare the table count and a few row counts with the live database, drop the scratch database, and record the result
# in $dir/.last-drill.json for /status. It never touches the live database except to read counts.
#   ./scripts/restore_drill.sh [dir] [--if-due]       --if-due: do nothing unless the last drill is more than 30 days old
# Needs BACKUP_REMOTE (same settings as backup.sh, with the key that decrypts: BACKUP_KEY_FILE, BACKUP_AGE_IDENTITY (age) or a gpg secret key), rclone or aws, psql, createdb/dropdb.
set -euo pipefail
dir="${1:-backups}"
due_only="${2:-}"
remote="${BACKUP_REMOTE:-}"
marker="$dir/.last-drill.json"
live="${DATABASE_URL_OWNER:-$DATABASE_URL}"
scratch="laris_drill_$$"
work=$(mktemp -d)
started=$(date +%s)
msg=""
silent=""
cleanup() { rc=$?
  psql "$admin" -qAtc "drop database if exists $scratch" >/dev/null 2>&1 || true
  rm -rf "$work"
  if [ $rc -ne 0 ] && [ -z "$silent" ]; then write false "${msg:-failed}"; fi
}
write() { local err="${2//[$'\n\r"\\']/ }"; err="${err:0:200}"
  printf '{"at": "%s", "ok": %s, "error": %s, "seconds": %s, "copy": "%s"}\n' "$(date -Iseconds)" "$1" "$([ -n "$err" ] && echo "\"$err\"" || echo null)" "$(( $(date +%s) - started ))" "${copy_name:-}" > "$marker.part"
  chmod 644 "$marker.part"; mv "$marker.part" "$marker"; }
copy_name=""
admin=$(printf '%s' "$live" | sed -E 's#^([a-z]+://[^/]+)/[^/?]*#\1/postgres#')  # the same server and options, the maintenance database
trap cleanup EXIT
mkdir -p "$dir"
if [ "$due_only" = "--if-due" ] && [ -z "$remote" ]; then exit 0; fi  # nothing off-site to test yet: say nothing, /status already says so
if [ "$due_only" = "--if-due" ] && [ -f "$marker" ]; then
  wait_days=30; grep -q '"ok": false' "$marker" && wait_days=0  # a failed drill is tried again the next day, not in a month
  [ -z "$(find "$marker" -mtime +"$wait_days" 2>/dev/null)" ] && exit 0
fi
[ -n "$remote" ] || { silent=1; echo "BACKUP_REMOTE is not set: there is no off-site copy to test" >&2; exit 2; }

names() { case "$remote" in s3://*) aws s3 ls "${remote%/}/" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} | awk '{print $4}';; *) rclone lsf "$remote" --files-only;; esac; }
get() { case "$remote" in s3://*) aws s3 cp "${remote%/}/$1" "$2" ${BACKUP_S3_ENDPOINT:+--endpoint-url "$BACKUP_S3_ENDPOINT"} --only-show-errors;; *) rclone copyto "$remote/$1" "$2";; esac; }
copy_name=$(names | grep -E '^laris-[0-9]{8}-[0-9]{6}\.sql\.gz\.(age|gpg|enc)$' | sort | tail -n 1 || true)
[ -n "$copy_name" ] || { msg="no off-site copy found in the bucket"; echo "$msg" >&2; exit 3; }
get "$copy_name" "$work/copy"
case "$copy_name" in
  *.age) age -d -i "${BACKUP_AGE_IDENTITY:?set BACKUP_AGE_IDENTITY to the age identity file}" "$work/copy" > "$work/dump.gz";;
  *.gpg) gpg --batch --yes -d "$work/copy" > "$work/dump.gz";;
  *.enc) openssl enc -d -aes-256-cbc -pbkdf2 -pass "file:${BACKUP_KEY_FILE:?set BACKUP_KEY_FILE}" -in "$work/copy" -out "$work/dump.gz";;
esac || { msg="could not decrypt $copy_name (wrong or missing key)"; echo "$msg" >&2; exit 4; }
gzip -t "$work/dump.gz" || { msg="the decrypted file is not a valid dump"; echo "$msg" >&2; exit 4; }

psql "$admin" -qAtc "create database $scratch" || { msg="could not create the scratch database (the database user needs CREATEDB)"; echo "$msg" >&2; exit 5; }
scratch_url=$(printf '%s' "$admin" | sed -E "s#^([a-z]+://[^/]+)/postgres#\1/$scratch#")  # anchored: a user called postgres must not be the part that is replaced
[ "$scratch_url" != "$live" ] && [ "$scratch_url" != "$admin" ] && [[ "$scratch_url" == */$scratch* ]] || { msg="DATABASE_URL has no database name, so the scratch database cannot be told apart from the live one"; echo "$msg" >&2; exit 5; }
# a dump is SQL that psql runs: refuse anything that could run a shell command or read a file (only COPY data escapes and pg_dump's own lines are expected)
unsafe=$(gunzip -c "$work/dump.gz" | LC_ALL=C grep -avxE '\\(un)?restrict [A-Za-z0-9]+' | LC_ALL=C grep -anP -i '(?<!\\)(?:\\\\)*\\(?:[^N.\\tnrbfvx0-7]|$)|(to|from)\s+program|pg_read_|pg_ls_dir|lo_(import|export)' | head -n 1 | cut -c1-60 || true)
[ -z "$unsafe" ] || { msg="the copy holds a psql command that is not plain data, so it was not loaded"; echo "$msg ($unsafe)" >&2; exit 4; }
# (a dump from a newer pg_dump than this server carries SET transaction_timeout, which an older server refuses; only that line is dropped)
gunzip -c "$work/dump.gz" | LC_ALL=C grep -av "^SET transaction_timeout = " | psql "$scratch_url" -q -v ON_ERROR_STOP=1 -1 >/dev/null || { msg="the dump did not load into the scratch database"; echo "$msg" >&2; exit 6; }
count() { psql "$1" -qAtc "$2"; }
t_live=$(count "$live" "select count(*) from information_schema.tables where table_schema='public'")
t_drill=$(count "$scratch_url" "select count(*) from information_schema.tables where table_schema='public'")
[ "$t_drill" -ge 1 ] && [ "$t_drill" -ge $(( t_live * 9 / 10 )) ] || { msg="table count $t_drill in the copy against $t_live live"; echo "$msg" >&2; exit 7; }
for t in tenants users parties documents; do
  n_live=$(count "$live" "select count(*) from $t" 2>/dev/null || echo 0)
  n_drill=$(count "$scratch_url" "select count(*) from $t")
  # the live database moves on after the copy (rows added or purged): the counts must stay within a tenth of each other
  [ "$n_drill" -le $(( n_live * 11 / 10 + 5 )) ] && [ "$n_drill" -ge $(( n_live * 9 / 10 )) ] || { msg="$t: $n_drill rows in the copy against $n_live live"; echo "$msg" >&2; exit 7; }
done
write true ""
echo "restore drill passed with $copy_name ($t_drill tables)"
