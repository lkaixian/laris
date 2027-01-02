# The database image: the stock one plus openssl, which makes the certificate for encrypted connections (scripts/db_tls.sh).
FROM postgres:16-alpine
RUN apk add --no-cache openssl
COPY scripts/db_tls.sh /db_tls.sh
ENTRYPOINT ["sh", "/db_tls.sh"]
