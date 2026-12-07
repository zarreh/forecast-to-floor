#!/usr/bin/env bash
# Export (on the dev machine) or import (on the VPS) the database seed: the curated data,
# backtest results, final forecast, optimisation parameters and plans. Nothing is trained on
# the server. The seed contains competition data, so it is not committed to git.
#
#   deploy/seed.sh export                 # -> artifacts/seed.sql.gz (uses the dev compose db)
#   deploy/seed.sh import seed.sql.gz     # on the VPS, into the prod compose db
set -euo pipefail
cd "$(dirname "$0")/.."
SCHEMAS=(core forecast optim)

case "${1:-}" in
  export)
    mkdir -p artifacts
    # Data schemas, then the Alembic version (so `f2f db migrate` knows the schema is current).
    # Two dumps: pg_dump ignores -n when -t is also given.
    args=(); for s in "${SCHEMAS[@]}"; do args+=(-n "$s"); done
    dump=(docker compose exec -T db pg_dump -U f2f -d f2f --no-owner --no-privileges)
    { "${dump[@]}" "${args[@]}"; "${dump[@]}" -t app.alembic_version; } \
      | gzip -9 > artifacts/seed.sql.gz
    ls -lh artifacts/seed.sql.gz
    ;;
  import)
    file="${2:?usage: deploy/seed.sh import <seed.sql.gz>}"
    compose=(docker compose -f docker-compose.prod.yml --env-file deploy/prod.env)
    for s in "${SCHEMAS[@]}"; do
      "${compose[@]}" exec -T db psql -U f2f -d f2f -q -c "DROP SCHEMA IF EXISTS $s CASCADE"
    done
    "${compose[@]}" exec -T db psql -U f2f -d f2f -q \
      -c "CREATE SCHEMA IF NOT EXISTS app" -c "DROP TABLE IF EXISTS app.alembic_version"
    gunzip -c "$file" | "${compose[@]}" exec -T db psql -U f2f -d f2f -q -v ON_ERROR_STOP=1
    # Apply any migrations newer than the seed.
    "${compose[@]}" exec -T app f2f db migrate
    ;;
  *)
    echo "usage: $0 export | import <seed.sql.gz>" >&2; exit 2 ;;
esac
