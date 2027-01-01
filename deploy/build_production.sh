#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "==> Checking production environment file..."
if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "ERROR: $BACKEND_DIR/.env not found. Copy backend/.env.production.example to backend/.env first." >&2
  exit 1
fi

echo "==> Running Django deployment checks and migrations..."
cd "$BACKEND_DIR"
"$PYTHON_BIN" manage.py makemigrations --check --dry-run
"$PYTHON_BIN" manage.py migrate --noinput
"$PYTHON_BIN" manage.py seed_roles
"$PYTHON_BIN" manage.py collectstatic --noinput
"$PYTHON_BIN" manage.py check --deploy

echo "==> Building React production bundle..."
cd "$FRONTEND_DIR"
npm ci
VITE_API_BASE_URL="${VITE_API_BASE_URL:-/api/v1}" npm run build

echo "==> Production build & migration complete."
