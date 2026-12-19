#!/usr/bin/env bash
set -euo pipefail

host=${DEPLOY_HOST:-thc-matias.duckdns.org}
key=${DEPLOY_KEY:-$HOME/.ssh/thc-deploy.pem}

ssh -i "$key" -o IdentitiesOnly=yes "ubuntu@$host" '
  set -e
  cd ~/thc
  git pull --ff-only
  docker compose -f compose.prod.yml --env-file .env.prod up -d --build
  docker image prune -f
'

echo "Deployed to https://$host"
