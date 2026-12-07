#!/usr/bin/env bash
# Build and (re)start the production stack on the VPS. Run from the repository root.
set -euo pipefail
cd "$(dirname "$0")/.."
test -f deploy/prod.env || { echo "Create deploy/prod.env first (see deploy/README.md)" >&2; exit 1; }
git pull --ff-only
docker compose -f docker-compose.prod.yml --env-file deploy/prod.env up -d --build
docker compose -f docker-compose.prod.yml --env-file deploy/prod.env exec -T app f2f db migrate
docker compose -f docker-compose.prod.yml --env-file deploy/prod.env ps
