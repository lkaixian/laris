# The backup service image: the stock postgres client plus the tools backup.sh and restore_drill.sh need.
# Python runs enterprise/backups.py, once a LARIS Enterprise server has a list of backup places.
# rclone (its own release: Debian's 1.60 uploads to Cloudflare R2 but then fails with 501 Not Implemented) uploads to R2, Backblaze B2 or any S3-compatible bucket; age encrypts; openssl and gpg come with the base image.
FROM postgres:16
RUN apt-get update \
 && apt-get install -y --no-install-recommends age ca-certificates python3-minimal python3-cryptography \
 && rm -rf /var/lib/apt/lists/*
COPY --from=rclone/rclone:1.76.1 /usr/local/bin/rclone /usr/local/bin/rclone
