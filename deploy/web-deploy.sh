#!/usr/bin/env bash
set -Eeuo pipefail

repo=/home/web/3dprint-web
site_root=/srv/3dprint-beer
release_root="$site_root/releases"
data_dir="$site_root/data"
backup_dir="$site_root/backups"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
commit=$(git -C "$repo" rev-parse --short=12 HEAD)
release_dir="$release_root/$stamp-$commit"
previous_release=$(readlink -f "$site_root/current" || true)
switched=0

rollback() {
  if [[ "$switched" == 1 && -n "$previous_release" && -d "$previous_release" ]]; then
    ln -sfn "$previous_release" "$site_root/current"
    sudo /usr/local/sbin/3dprint-webctl restart || true
  fi
}
trap rollback ERR

cd "$repo"
"$repo/.venv/bin/python" -m pytest -q
install -d -m 0750 "$release_root" "$data_dir" "$data_dir/uploads" "$data_dir/downloads"
install -d -m 0700 "$backup_dir"

mkdir "$release_dir"
rsync -a --delete \
  --exclude .git --exclude .venv --exclude .tmp --exclude instance \
  "$repo/" "$release_dir/"
chmod 0755 "$release_dir/deploy/backup.sh"
"$site_root/venv/bin/pip" install --disable-pip-version-check --requirement "$release_dir/requirements.txt"

if [[ -f "$data_dir/3dprint-beer.sqlite3" ]]; then
  python3 - "$data_dir/3dprint-beer.sqlite3" "$backup_dir/pre-deploy-$stamp-$commit.sqlite3" <<'PY'
import sqlite3
import sys
source = sqlite3.connect(sys.argv[1])
target = sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
source.close()
target.close()
PY
fi

ln -sfn "$release_dir" "$site_root/current"
switched=1
sudo /usr/local/sbin/3dprint-webctl restart

for _ in {1..20}; do
  if curl --fail --silent http://127.0.0.1:8787/healthz >/dev/null; then
    switched=0
    echo "Deployed $commit to $release_dir"
    exit 0
  fi
  sleep 1
done

echo "Health check failed." >&2
exit 1
