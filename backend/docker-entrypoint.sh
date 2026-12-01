#!/bin/sh
set -e

# LegalCase AI Backend Container Entrypoint
echo "[LegalCase AI] Starting Backend service initialization..."

# Run database migrations if RUN_MIGRATIONS is set to true
if [ "$RUN_MIGRATIONS" = "true" ]; then
    echo "[LegalCase AI] RUN_MIGRATIONS=true: Checking database readiness and running Alembic migrations..."
    python -c "
import os, time, sys
from urllib.parse import urlparse
import socket

db_url = os.environ.get('DATABASE_URL', '')
if not db_url:
    sys.exit(0)

parsed = urlparse(db_url)
host = parsed.hostname or '127.0.0.1'
port = parsed.port or 5432

print(f'Waiting for PostgreSQL at {host}:{port}...')
for i in range(30):
    try:
        s = socket.create_connection((host, port), timeout=2)
        s.close()
        print('PostgreSQL is accessible.')
        sys.exit(0)
    except Exception:
        time.sleep(1)

print('Timeout waiting for PostgreSQL.', file=sys.stderr)
sys.exit(1)
"
    alembic upgrade head
    echo "[LegalCase AI] Database migrations applied successfully."
fi

# Execute the main container process
exec "$@"
