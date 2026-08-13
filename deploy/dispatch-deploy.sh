#!/usr/bin/env bash
set -euo pipefail

# Root-owned forced-command entrypoint for the deploy3dprint SSH account.
commit=${SSH_ORIGINAL_COMMAND:-}
if [[ ! "$commit" =~ ^[0-9a-f]{40}$ ]]; then
    echo "A full Git commit SHA is required." >&2
    exit 2
fi
exec sudo -n /usr/local/sbin/deploy-3dprint-beer "$commit"
