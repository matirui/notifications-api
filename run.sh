#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

env_file=.env.prod
compose=(docker compose -f compose.prod.yml --env-file "$env_file")

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }

if [ ! -f "$env_file" ]; then
  key=$(mktemp)
  openssl ecparam -name prime256v1 -genkey -noout -out "$key"
  VAPID_PRIVATE_KEY=$(openssl ec -in "$key" -outform DER 2>/dev/null | tail -c +8 | head -c 32 | b64url)
  VAPID_PUBLIC_KEY=$(openssl ec -in "$key" -pubout -outform DER 2>/dev/null | tail -c 65 | b64url)
  rm "$key"
  POSTGRES_PASSWORD=$(openssl rand -hex 16)
  SECRET_KEY=$(openssl rand -hex 32)
  export VAPID_PRIVATE_KEY VAPID_PUBLIC_KEY POSTGRES_PASSWORD SECRET_KEY

  umask 077
  envsubst '$VAPID_PRIVATE_KEY $VAPID_PUBLIC_KEY $POSTGRES_PASSWORD $SECRET_KEY' \
    < .env.prod.example > "$env_file"

  echo "Created $env_file from .env.prod.example. Add real MAIL_* and TWILIO_* values to send email and SMS."
fi

"${compose[@]}" up -d --build

echo
echo "App:     https://localhost"
echo "Swagger: https://localhost/docs"
echo "Stop:    ${compose[*]} down"
