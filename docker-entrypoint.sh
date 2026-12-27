#!/bin/sh
set -e

echo "Applying database migrations..."
flask --app app.py db upgrade

if [ "${AUTO_SEED_DEMO:-false}" = "true" ]; then
  echo "Seeding initial demo data (idempotent)..."
  flask --app app.py seed
fi

exec gunicorn \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${GUNICORN_WORKERS:-2}" \
  --threads "${GUNICORN_THREADS:-4}" \
  --access-logfile "-" \
  --error-logfile "-" \
  "app:app"
