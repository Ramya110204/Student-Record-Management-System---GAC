#!/usr/bin/env sh
set -e

echo "Waiting for MySQL at ${DB_HOST:-db}:${DB_PORT:-3306}..."
python - <<'EOF'
import os, socket, time
host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "3306"))
for _ in range(30):
    try:
        with socket.create_connection((host, port), timeout=2):
            break
    except OSError:
        time.sleep(2)
else:
    raise SystemExit("MySQL did not become ready in time.")
EOF

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
