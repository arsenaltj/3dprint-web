# Production checklist

## Before switch

- Back up `/etc/caddy/Caddyfile` and `/var/www/html/index.html` with a UTC timestamp.
- Verify Python 3, `venv`, `curl`, `tar`, Caddy and systemd.
- Create `/etc/3dprint-beer.env` as root with mode `0600`.
- Keep Gunicorn on `127.0.0.1:8787`; do not open a firewall port.
- Run `flask seed` once with the generated initial administrator password.
- Remove `ADMIN_PASSWORD` from the environment file after seeding.

## Health and behavior

- `curl http://127.0.0.1:8787/healthz` returns JSON status `ok`.
- Public home, knowledge, progress and about pages return 200.
- `/admin/` redirects to `/admin/login` when logged out.
- Login works and a bad CSRF request returns 400.
- Draft and private content do not appear in `/knowledge` or the sitemap.

## Caddy switch

- Replace only the `3dprint.beer www.3dprint.beer` site block.
- Run `caddy validate --config /etc/caddy/Caddyfile` before reload.
- Reload, do not restart, Caddy.
- Verify HTTPS and security headers from outside the server.

## Backup and rollback

- Run `systemctl start 3dprint-beer-backup.service` once and inspect output.
- Confirm the timer is enabled.
- If public verification fails, restore the timestamped Caddyfile and reload Caddy.
- Previous app releases remain under `/opt/3dprint-beer/releases`; point `current` back to the previous release and restart the service to roll back application code.

