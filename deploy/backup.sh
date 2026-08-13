#!/usr/bin/env bash
set -euo pipefail

data_dir=/var/lib/3dprint-beer
backup_dir=/var/backups/3dprint-beer
stamp=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$backup_dir"

python3 - "$data_dir/3dprint-beer.sqlite3" "$backup_dir/database-$stamp.sqlite3" <<'PY'
import sqlite3
import sys
source = sqlite3.connect(sys.argv[1])
target = sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
source.close()
target.close()
PY

if [ -d "$data_dir/uploads" ]; then
  tar -C "$data_dir" -czf "$backup_dir/uploads-$stamp.tar.gz" uploads
fi
find "$backup_dir" -type f -mtime +14 -delete

