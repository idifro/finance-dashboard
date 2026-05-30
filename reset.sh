#!/usr/bin/env bash
# reset.sh — wipe all data and start fresh
# Usage: ./reset.sh
# Does NOT restart containers or drop/recreate tables (migrations stay intact).

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Truncating all data tables..."
docker compose -f "$SCRIPT_DIR/docker-compose.yml" exec -T postgres psql -U pfd -d personal_finance -c "
TRUNCATE staged_transactions, statements, file_passwords, holdings_snapshots, raw_files RESTART IDENTITY CASCADE;
"

echo "==> Deleting raw uploaded files..."
find "$SCRIPT_DIR/data/raw" -type f ! -name '.gitkeep' -delete

echo "==> Done. All data cleared. Upload new files to start fresh."
