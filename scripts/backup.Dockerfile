# The backup service image: the stock postgres client plus the tools backup.sh and restore_drill.sh need.
# Python runs enterprise/backups.py, once a LARIS Enterprise server has a list of backup places.
# rclone uploads to Cloudflare R2, Backblaze B2 or any S3-compatible bucket; age encrypts; openssl and gpg come with the base image.
FROM postgres:16
RUN apt-get update \
 && apt-get install -y --no-install-recommends rclone age ca-certificates python3-minimal python3-cryptography \
 && rm -rf /var/lib/apt/lists/*
