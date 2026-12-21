#!/bin/sh
# Copias de seguridad periódicas de la base de datos (pg_dump comprimido con gzip).
# Variables: PGHOST, PGUSER, PGPASSWORD y PGDATABASE (las usa pg_dump),
#            BACKUP_KEEP (cuántas copias conservar) y BACKUP_INTERVAL_HOURS (cada cuánto).
set -u

DIR=/backups
KEEP="${BACKUP_KEEP:-14}"
INTERVAL=$(( ${BACKUP_INTERVAL_HOURS:-24} * 3600 ))

backup() {
    # Si se reinicia el stack varias veces seguidas, no se acumulan copias idénticas.
    if find "$DIR" -name 'appgastos-*.sql.gz' -mmin -60 2>/dev/null | grep -q .; then
        echo "Ya hay una copia de la última hora; no se crea otra."
        return
    fi
    file="$DIR/appgastos-$(date -u +%Y%m%d-%H%M%S).sql.gz"
    # Se escribe con otro nombre y se renombra al final: nunca queda una copia a medias.
    if pg_dump --clean --if-exists --no-owner -f "$file.sql.tmp" && gzip -f "$file.sql.tmp" \
        && mv "$file.sql.tmp.gz" "$file"; then
        echo "Copia creada: $file ($(du -h "$file" | cut -f1))"
    else
        echo "ERROR: no se pudo crear la copia de seguridad." >&2
        rm -f "$file.sql.tmp" "$file.sql.tmp.gz"
        return
    fi
    ls -1t "$DIR"/appgastos-*.sql.gz | tail -n +"$((KEEP + 1))" | xargs -r rm -f --
}

trap 'exit 0' TERM INT
echo "Copias cada $((INTERVAL / 3600)) h en $DIR, conservando las últimas $KEEP."
while true; do
    backup
    sleep "$INTERVAL" &
    wait $!
done
