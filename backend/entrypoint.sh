#!/bin/sh
set -e

if [ "${WAIT_FOR_DB:-true}" = "true" ]; then
  python manage.py wait_for_db --timeout 60
fi

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  python manage.py migrate --noinput
fi

exec "$@"
