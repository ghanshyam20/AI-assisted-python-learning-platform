#!/usr/bin/env bash
set -euo pipefail

echo "=== Installing frontend dependencies ==="
cd frontend
npm ci

echo "=== Building React ==="
npm run build
cd ..

echo "=== Installing backend dependencies ==="
python -m pip install -r backend/requirements.txt

echo "=== Copying React build ==="
mkdir -p backend/frontend_dist
cp -a frontend/dist/. backend/frontend_dist/

echo "=== Collecting Django static files ==="
cd backend
python manage.py collectstatic --noinput

echo "=== Build completed ==="
