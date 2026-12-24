#!/bin/bash
# Back up the PostgreSQL database from the running Compose stack.
set -euo pipefail
mkdir -p backups
STAMP=$(date +%Y%m%d-%H%M%S)
docker compose exec -T postgres pg_dump -U rag -d rag -Fc > "backups/rag-${STAMP}.dump"
echo "Backup written to backups/rag-${STAMP}.dump"
ls -lh "backups/rag-${STAMP}.dump"
