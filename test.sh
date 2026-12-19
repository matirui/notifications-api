#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

container=thc-test-db
port=${TEST_DB_PORT:-5433}

docker run -d --rm --name "$container" \
  -e POSTGRES_USER=thc -e POSTGRES_PASSWORD=thc -e POSTGRES_DB=thc_test \
  -p "$port:5432" postgres:18 >/dev/null
trap 'docker stop "$container" >/dev/null' EXIT

until docker exec "$container" pg_isready -U thc -d thc_test >/dev/null 2>&1; do sleep 1; done

cd app
DB_URL="postgresql+asyncpg://thc:thc@localhost:$port/thc" \
SECRET_KEY=test-only-secret-key-not-used-anywhere-else \
TWILIO_ACCOUNT_SID=ACtest TWILIO_AUTH_TOKEN=test TWILIO_FROM_NUMBER=+15005550006 \
VAPID_PUBLIC_KEY=test VAPID_PRIVATE_KEY=test \
uv run pytest --cov --cov-report=term-missing "$@"
