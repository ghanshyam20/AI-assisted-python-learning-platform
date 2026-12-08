#!/usr/bin/env bash
set -euo pipefail

cd backend

echo "=== Applying database migrations ==="
python manage.py migrate --noinput

echo "=== Starting PyLearn ==="
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers 2 \
  --timeout 120
