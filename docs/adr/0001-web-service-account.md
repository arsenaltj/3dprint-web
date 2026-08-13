# ADR 0001: Isolate 3dprint.beer under the `web` service account

## Status

Accepted on 2026-08-13.

## Context

The site originally ran as `www-data`, while releases lived under `/opt` and mutable data lived under `/var/lib`. A collaborator needs SSH and Codex access for this website without receiving root access or access to unrelated services.

## Decision

- Use one dedicated Linux account, `web`, with public-key-only SSH.
- Keep the editable Git checkout at `/home/web/3dprint-web`.
- Keep production releases, virtual environment, data and backups under `/srv/3dprint-beer`.
- Run `3dprint-beer.service` and its backup job as `web:web`.
- Keep Caddy, systemd unit files and the production environment file root-managed.
- Grant `web` passwordless sudo only for a root-owned, argument-validating `3dprint-webctl` wrapper that can restart or inspect this one service.
- Deploy from the checkout with a `web`-owned script that tests, backs up, stages a release, switches the `current` symlink, restarts only this service, health-checks and rolls back on failure.

## Consequences

Collaborators sharing `web` can read and change all website code and data, including the website session secret visible to the running process. They cannot administer Caddy, SSH, firewall rules, system packages or other services. A shared Linux identity does not provide per-person shell audit attribution; Git authorship and the application audit log remain the attribution mechanisms.
