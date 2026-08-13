#!/usr/bin/env bash
set -euo pipefail

release_archive=${1:?Usage: deploy.sh RELEASE_ARCHIVE}
release_root=/opt/3dprint-beer/releases
release_name=$(date -u +%Y%m%dT%H%M%SZ)
release_dir="$release_root/$release_name"

install -d -m 0755 "$release_root" /opt/3dprint-beer
install -d -o www-data -g www-data -m 0750 /var/lib/3dprint-beer /var/lib/3dprint-beer/uploads
install -d -m 0700 /var/backups/3dprint-beer
mkdir -p "$release_dir"
tar -xzf "$release_archive" -C "$release_dir"
python3 -m venv /opt/3dprint-beer/venv
/opt/3dprint-beer/venv/bin/pip install --disable-pip-version-check -r "$release_dir/requirements.txt"
ln -sfn "$release_dir" /opt/3dprint-beer/current
chown -R root:root "$release_dir"
chmod +x "$release_dir/deploy/backup.sh"

install -m 0644 "$release_dir/deploy/3dprint-beer.service" /etc/systemd/system/
install -m 0644 "$release_dir/deploy/3dprint-beer-backup.service" /etc/systemd/system/
install -m 0644 "$release_dir/deploy/3dprint-beer-backup.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable 3dprint-beer.service 3dprint-beer-backup.timer
systemctl start 3dprint-beer-backup.timer

echo "Release installed. Run 'flask seed' before starting 3dprint-beer.service for the first time."
