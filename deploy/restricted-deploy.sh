#!/usr/bin/env bash
set -Eeuo pipefail

# Installed as /usr/local/sbin/deploy-3dprint-beer and invoked only by the validated dispatcher.
commit=${1:-}
if [[ ! "$commit" =~ ^[0-9a-f]{40}$ ]]; then
    echo "A full Git commit SHA is required." >&2
    exit 2
fi

release_root=/opt/3dprint-beer/releases
release_dir="$release_root/$commit"
archive_url="https://github.com/arsenaltj/3dprint-web/archive/$commit.tar.gz"
work_dir=$(mktemp -d /tmp/3dprint-beer-deploy.XXXXXX)
previous_release=$(readlink -f /opt/3dprint-beer/current || true)
switched=0

main_commit=$(git ls-remote https://github.com/arsenaltj/3dprint-web.git refs/heads/main | cut -f1)
if [[ "$commit" != "$main_commit" ]]; then
    echo "Only the current main commit may be deployed." >&2
    exit 3
fi

cleanup() {
    rm -rf -- "$work_dir"
}
rollback() {
    if [[ "$switched" == 1 && -n "$previous_release" && -d "$previous_release" ]]; then
        ln -sfn "$previous_release" /opt/3dprint-beer/current
        systemctl restart 3dprint-beer.service || true
    fi
}
trap cleanup EXIT
trap rollback ERR

install -d -m 0755 "$release_root"
if [[ ! -d "$release_dir" ]]; then
    curl --fail --location --silent --show-error "$archive_url" -o "$work_dir/release.tar.gz"
    mkdir "$work_dir/source"
    tar -xzf "$work_dir/release.tar.gz" -C "$work_dir/source" --strip-components=1
    mv "$work_dir/source" "$release_dir"
    chown -R root:root "$release_dir"
fi

python3 -m venv "$release_dir/.venv"
"$release_dir/.venv/bin/pip" install --disable-pip-version-check --requirement "$release_dir/requirements.txt"

if [[ -f /var/lib/3dprint-beer/3dprint-beer.sqlite3 ]]; then
    install -d -m 0700 /var/backups/3dprint-beer
    cp --preserve=mode,ownership,timestamps /var/lib/3dprint-beer/3dprint-beer.sqlite3 \
        "/var/backups/3dprint-beer/pre-deploy-$(date -u +%Y%m%dT%H%M%SZ)-$commit.sqlite3"
fi

ln -sfn "$release_dir" /opt/3dprint-beer/current
switched=1
cd "$release_dir"
set -a
# shellcheck disable=SC1091
source /etc/3dprint-beer.env
set +a
runuser -u www-data --preserve-environment -- "$release_dir/.venv/bin/flask" --app wsgi:app init-db
chown -R www-data:www-data /var/lib/3dprint-beer
systemctl restart 3dprint-beer.service
for _ in {1..20}; do
    if curl --fail --silent http://127.0.0.1:8787/healthz >/dev/null; then
        switched=0
        echo "Deployed $commit"
        exit 0
    fi
    sleep 1
done
echo "Health check failed." >&2
exit 1
