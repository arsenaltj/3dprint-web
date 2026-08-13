# Codex collaboration rules

This repository contains only the `3dprint.beer` website. Keep changes scoped to this site.

## Required checks

- Run `python -m pytest -q` before proposing a change.
- Preserve existing public URLs and migrate existing SQLite data without data loss.
- Keep the application bound to `127.0.0.1:8787` in production.
- Never commit credentials, SSH keys, production databases, uploaded media, or `.env` files.

## Security boundaries

- `publisher` users may manage articles, roadmap items, and media.
- Only `owner` users may manage accounts or view the audit log.
- Changes under `.github/workflows/`, `deploy/`, or to authentication/database schema files require repository-owner review.
- Do not modify Caddy configuration, firewall rules, SSH configuration, or unrelated server services from this repository.
- Pull requests must not deploy automatically. Production deployment happens only after reviewed code reaches `main`.

## Code style

- Keep Flask handlers small and use parameterized SQL.
- Require CSRF validation for every state-changing browser request.
- Add targeted tests for permissions, migrations, and public visibility behavior.
