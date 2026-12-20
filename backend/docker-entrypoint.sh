#!/bin/sh
set -e
# Aplica las migraciones pendientes antes de arrancar la API.
alembic upgrade head
exec "$@"
