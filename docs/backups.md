# Backups: off-site, encrypted, with a restore proof

The `backup` service (docker-compose.yml) dumps the database once a day into `./backups`. Set `BACKUP_REMOTE` and it also sends an **encrypted** copy to a bucket you own, keeps old copies for as long as you choose, and once a month proves the newest off-site copy restores. `/status` and the owner's System status show the result.

A LARIS Enterprise server can have several backup places, each with its own times and contents ([ENTERPRISE.md](ENTERPRISE.md), Backup places). Once it has a list of them, `enterprise/backups.py` does this work instead of `scripts/backup.sh`, with the same file names and the same encryption.

What each state means:

| /status Backups | Meaning | What to do |
|---|---|---|
| Working | A copy left this machine in the last 30 h, and the last restore drill passed or is not due | Nothing |
| Attention: "Backups stay on this machine only" | No `BACKUP_REMOTE` yet | Do the set-up below |
| Attention: off-site copy older than 30 h | The upload is failing or the service stopped | `docker compose logs backup`, check the bucket keys |
| Attention: restore drill due | No drill for 40 days | `docker compose exec backup bash /restore_drill.sh /backups` |
| Problem | No dump in 36 h, the last run failed, or the last drill failed | Read the log line named in the message |

## Set up (once, about 20 minutes)

1. **Bucket.** Create a private bucket on Cloudflare R2 or Backblaze B2 (or any S3-compatible store) and an access key limited to that bucket. Turn on no public access.
2. **Folder for secrets.** On the Pi, in the LARIS folder: `mkdir backup-config && chmod 700 backup-config`. It is ignored by git and by the Docker build.
3. **rclone config.** `backup-config/rclone.conf`, for example for R2:
   ```
   [r2]
   type = s3
   provider = Cloudflare
   access_key_id = ...
   secret_access_key = ...
   endpoint = https://<account>.r2.cloudflarestorage.com
   no_check_bucket = true      # the key is for one bucket only
   ```
   Then set `BACKUP_REMOTE=r2:<bucket>/laris` in `.env`. (An `s3://bucket/path` value uses the aws CLI instead if you add it to the image, with `BACKUP_S3_ENDPOINT`.)
4. **Encryption key.** Pick one. The dump never leaves the Pi unencrypted.
   - *age* (best): `age-keygen -o backup-config/age-identity.txt`, put the printed public key in `.env` as `BACKUP_AGE_RECIPIENT=age1...`. Keep a second copy of `age-identity.txt` off the Pi (a password manager): without it the copies cannot be opened.
   - *openssl*: `openssl rand -base64 48 > backup-config/backup.key; chmod 600 backup-config/backup.key`. Keep a copy off the Pi as well.
   - *gpg*: import your public key on the Pi and set `BACKUP_GPG_RECIPIENT`.
5. **Retention** (optional, in `.env`): `BACKUP_KEEP_LOCAL_DAYS` and `BACKUP_KEEP_REMOTE_DAYS`, both 90 by default. The newest 7 copies are always kept, whatever their age. The privacy notice says backups are deleted after 90 days: if you keep remote copies longer, change that text (src/privacypage.py).
6. **Start it.** `docker compose up -d --build backup`, then `docker compose logs backup`. The first line printed is the new dump. Within a minute `/status` shows Backups as Working.
7. **Prove it once.** `docker compose exec backup bash /restore_drill.sh /backups` should print `restore drill passed`.

## What the drill does

It downloads the newest off-site copy, decrypts it, loads it into a temporary database (`laris_drill_<pid>`), checks the table count and the row counts of tenants, users, parties and documents against the live database (the copy may be a day behind but never more than a tenth smaller), drops the temporary database, and records the result. It only reads the live database. The database user must be allowed to create a database (the compose `laris` user is).

## Restore from an off-site copy

On a new machine, or after a disk failure:
```bash
rclone copyto r2:<bucket>/laris/laris-<time>.sql.gz.age ./copy.age
age -d -i age-identity.txt copy.age > laris-<time>.sql.gz         # openssl: openssl enc -d -aes-256-cbc -pbkdf2 -pass file:backup.key -in copy.enc -out laris-<time>.sql.gz
./scripts/restore.sh laris-<time>.sql.gz                           # see docs/deploy.md; it asks you to type "restore"
```

## Files the scripts leave in ./backups (read by the app, no secrets in them)

- `.last-run.json`: when it ran, whether each step worked (dump, encrypt, upload), the last successful upload time, size, seconds and the method.
- `.last-drill.json`: when the last drill ran and whether it passed.

## If something is missing

`backup.sh` says so and exits without uploading: no encryption set (`BACKUP_AGE_RECIPIENT`, `BACKUP_GPG_RECIPIENT` or `BACKUP_KEY_FILE`), or no `rclone`/`aws` in the image. The local dump is still made. It never uploads an unencrypted copy.
