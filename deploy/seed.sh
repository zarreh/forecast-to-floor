#!/usr/bin/env bash
# The database seed: the curated data, backtest results, final forecast, SHAP explanations,
# optimisation parameters and plans, committed at data/seed/seed.sql.gz. Nothing is trained on
# the server, and a fresh clone has everything it needs.
#
#   deploy/seed.sh export        # dev db -> data/seed/seed.sql.gz (after new results)
#   deploy/seed.sh load          # data/seed/seed.sql.gz -> the dev compose db (make seed)
#   deploy/seed.sh import        # data/seed/seed.sql.gz -> the prod compose db (on the VPS)
#   deploy/seed.sh import FILE   # the same, from another seed file
set -euo pipefail
cd "$(dirname "$0")/.."
SCHEMAS=(core forecast optim)
SEED=data/seed/seed.sql.gz
DB="${F2F_DB:-f2f}"

case "${1:-}" in
  export)
    mkdir -p data/seed
    # Data schemas, then the Alembic version (so `f2f db migrate` knows the schema is current).
    # Two dumps: pg_dump ignores -n when -t is also given.
    args=(); for s in "${SCHEMAS[@]}"; do args+=(-n "$s"); done
    dump=(docker compose exec -T db pg_dump -U f2f -d "$DB" --no-owner --no-privileges)
    { "${dump[@]}" "${args[@]}"; "${dump[@]}" -t app.alembic_version; } \
      | gzip -9 > "$SEED"
    ls -lh "$SEED"
    ;;
  load | import)
    file="${2:-$SEED}"
    if [ "$1" = import ]; then
      compose=(docker compose -f docker-compose.prod.yml --env-file deploy/prod.env)
    else
      compose=(docker compose)
    fi
    for s in "${SCHEMAS[@]}"; do
      "${compose[@]}" exec -T db psql -U f2f -d "$DB" -q -c "DROP SCHEMA IF EXISTS $s CASCADE"
    done
    "${compose[@]}" exec -T db psql -U f2f -d "$DB" -q \
      -c "CREATE SCHEMA IF NOT EXISTS app" -c "DROP TABLE IF EXISTS app.alembic_version"
    gunzip -c "$file" | "${compose[@]}" exec -T db psql -U f2f -d "$DB" -q -v ON_ERROR_STOP=1
    # Apply any migrations newer than the seed.
    if [ "$1" = import ]; then
      "${compose[@]}" exec -T app f2f db migrate
    else
      uv run f2f db migrate
    fi
    ;;
  *)
    echo "usage: $0 export | load | import [seed.sql.gz]" >&2; exit 2 ;;
esac
