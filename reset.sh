#!/usr/bin/env bash
# reset.sh — wipe all data and start fresh
# Usage: ./reset.sh
# Truncates all data tables and deletes uploaded files. Schema (migrations) stays intact.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Starting postgres (no-op if already running)..."
docker compose -f "$SCRIPT_DIR/docker-compose.yml" up -d postgres

echo "==> Waiting for postgres to be ready..."
until docker compose -f "$SCRIPT_DIR/docker-compose.yml" exec -T postgres \
  pg_isready -U pfd -d personal_finance -q 2>/dev/null; do
  printf "."
  sleep 1
done
echo " ready."

echo "==> Truncating all data tables..."
docker compose -f "$SCRIPT_DIR/docker-compose.yml" exec -T postgres \
  psql -U pfd -d personal_finance -c "
DO \$\$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'staged_transactions','statements','file_passwords',
    'holdings_snapshots','raw_files','users'
  ]
  LOOP
    IF EXISTS (
      SELECT FROM pg_tables WHERE schemaname='public' AND tablename=tbl
    ) THEN
      EXECUTE 'TRUNCATE ' || tbl || ' RESTART IDENTITY CASCADE';
      RAISE NOTICE 'Truncated %', tbl;
    ELSE
      RAISE NOTICE 'Skipped % (table does not exist yet)', tbl;
    END IF;
  END LOOP;
END;
\$\$;
"

echo "==> Deleting raw uploaded files..."
find "$SCRIPT_DIR/data/raw" -type f ! -name '.gitkeep' -delete

echo "==> Done. Register a new user and upload files to start fresh."
