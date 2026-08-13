#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
    echo "Run this setup as root." >&2
    exit 1
fi
if [[ $# -ne 1 || ! -f "$1" ]]; then
    echo "Usage: setup-restricted-deploy.sh DEPLOY_PUBLIC_KEY_FILE" >&2
    exit 2
fi

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
deploy_user=deploy3dprint
deploy_home=/var/lib/deploy3dprint

if ! id "$deploy_user" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "$deploy_home" --shell /bin/bash "$deploy_user"
fi

install -o root -g root -m 0755 "$script_dir/restricted-deploy.sh" /usr/local/sbin/deploy-3dprint-beer
install -o root -g root -m 0755 "$script_dir/dispatch-deploy.sh" /usr/local/sbin/dispatch-deploy-3dprint-beer
install -o root -g root -m 0644 "$script_dir/3dprint-beer.service" /etc/systemd/system/3dprint-beer.service

install -d -o "$deploy_user" -g "$deploy_user" -m 0700 "$deploy_home/.ssh"
public_key=$(<"$1")
if [[ ! "$public_key" =~ ^ssh-ed25519[[:space:]] ]]; then
    echo "Only an Ed25519 public key is accepted." >&2
    exit 3
fi
printf 'command="/usr/local/sbin/dispatch-deploy-3dprint-beer",no-agent-forwarding,no-port-forwarding,no-pty,no-user-rc,no-X11-forwarding %s\n' \
    "$public_key" > "$deploy_home/.ssh/authorized_keys"
chown "$deploy_user:$deploy_user" "$deploy_home/.ssh/authorized_keys"
chmod 0600 "$deploy_home/.ssh/authorized_keys"

printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/deploy-3dprint-beer *\n' "$deploy_user" \
    > /etc/sudoers.d/3dprint-beer-deploy
chmod 0440 /etc/sudoers.d/3dprint-beer-deploy
visudo -cf /etc/sudoers.d/3dprint-beer-deploy >/dev/null
systemctl daemon-reload

echo "Restricted deployment account configured."
