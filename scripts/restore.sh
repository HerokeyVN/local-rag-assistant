#!/bin/bash
# Restore a backup created by scripts/backup.sh. Usage: scripts/restore.sh backups/rag-YYYYMMDD-HHMMSS.dump
set -euo pipefail
if [ $# -ne 1 ] || [ ! -f "$1" ]; then
  echo "Usage: $0 <backup-file.dump>" >&2
  exit 1
fi
docker compose exec -T postgres pg_restore -U rag -d rag --clean --if-exists < "$1"
echo "Restore finished from $1"
echo "Verify with: curl http://localhost:8000/api/health"
