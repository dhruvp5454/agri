#!/usr/bin/env sh
set -eu

# Wait for PostgreSQL when DATABASE_URL is configured
if [ -n "${DATABASE_URL:-}" ]; then
  echo "Waiting for PostgreSQL..."
  python - <<'PY'
import os, sys, time
from urllib.parse import urlparse
import socket

url = urlparse(os.environ["DATABASE_URL"])
host = url.hostname or "db"
port = url.port or 5432

for _ in range(30):
    try:
        with socket.create_connection((host, port), timeout=2):
            sys.exit(0)
    except OSError:
        time.sleep(1)

print(f"Timed out waiting for PostgreSQL at {host}:{port}", file=sys.stderr)
sys.exit(1)
PY
fi

python manage.py migrate --noinput
python manage.py seed_roles
python manage.py collectstatic --noinput

exec "$@"
