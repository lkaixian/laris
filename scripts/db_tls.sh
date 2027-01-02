#!/bin/sh
# Starts the database with a certificate of its own (scripts/db.Dockerfile), so that what LARIS and the backup say to it is encrypted and they can check
# that it really is this database (PGSSLMODE=verify-full in docker-compose.yml). Made once, kept in the volume `dbcert`; the key never leaves it.
# The dates are wide on purpose: a computer with a flat battery can start in the wrong year, and the database must still be reachable then.
set -e
cd /certs
if [ ! -s server.key ] || [ ! -s server.crt ]; then
  umask 077
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -keyout key.new -out crt.new \
    -subj /CN=db -addext subjectAltName=DNS:db -not_before 20200101000000Z -not_after 20991231235959Z 2>/dev/null
  chown postgres key.new; chmod 644 crt.new
  mv crt.new server.crt; mv key.new server.key
fi
exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/certs/server.crt -c ssl_key_file=/certs/server.key "$@"
