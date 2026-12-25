# Kandev container workstation installation

This repository manages a local, persistent Kandev control plane with small Bash lifecycle commands and a separate read-only GitHub capability checker. Kandev runs in an unprivileged container, binds to host loopback by default, and stores its state in the `kandev-data` named volume mounted at `/data`.

## Quick start

```bash
./scripts/install.sh
./scripts/start.sh
./scripts/status.sh
./scripts/verify.sh
python3 scripts/github-check.py
```

`install.sh` pulls and inspects the image and creates the volume; it intentionally does not start the service. Open `http://127.0.0.1:38429` after `start.sh` reports readiness.

## Architecture and support

The scripts target Linux with Bash 4.3+, Python 3, curl, Git, and either rootless Podman or an accessible Docker daemon. Rootless Podman is preferred because it limits daemon privileges; Docker is used only when Podman is unavailable or explicitly selected. The official image supports Linux amd64 and arm64.

The host publishes `127.0.0.1:38429` to Kandev's internal TCP 38429. The container is not privileged, uses neither host networking nor a runtime socket, and receives no GitHub token. The official `/ready` endpoint supplies readiness. The named volume preserves the SQLite database, worktrees, tasks, sessions, CLI home, logs, and related runtime state.

## Prerequisites

On Ubuntu, install one runtime plus the common tools (review package changes before running):

```bash
sudo apt update
sudo apt install podman git curl python3
```

Verify rootless Podman with `podman info`. On other distributions, use the distribution's supported Podman package. If rootless Podman is not viable, install Docker Engine from Docker's official distribution-specific instructions, then ensure the current user can access the daemon without placing credentials in this repository. The scripts do not invoke `sudo` or alter system runtime configuration.

## Configuration

Copy only the settings you need from `.env.example` into the already ignored `.env`. Precedence is: explicit process environment, `.env`, built-in defaults.

| Variable | Default | Purpose |
|---|---|---|
| `CONTAINER_RUNTIME` | `auto` | `auto`, `podman`, or `docker` |
| `KANDEV_IMAGE` | `ghcr.io/kdlbs/kandev` | Image repository or digest reference |
| `KANDEV_VERSION` | `latest` | Image tag when the image has no tag/digest |
| `KANDEV_CONTAINER_NAME` | `kandev` | Container name |
| `KANDEV_VOLUME_NAME` | `kandev-data` | Persistent named volume |
| `KANDEV_BIND_ADDRESS` | `127.0.0.1` | Published host address |
| `KANDEV_PORT` | `38429` | Published host port |
| `KANDEV_RESTART_POLICY` | `unless-stopped` | Runtime restart policy |
| `KANDEV_STARTUP_TIMEOUT` | `120` | Readiness timeout in seconds |
| `GITHUB_TOKEN` | empty | Optional PAT for the separate checker |
| `GITHUB_OWNER` / `GITHUB_REPOSITORY` | derived from origin | Repository checked through GitHub REST |

The checker also recognizes `GH_TOKEN`, `GITHUB_PAT`, and `GITHUB_PERSONAL_ACCESS_TOKEN` without renaming them. Dotenv parsing is deliberately limited and does not execute shell syntax.

## Lifecycle and verification

Use `./scripts/stop.sh` to stop without removing data and `./scripts/restart.sh` to restart and recheck readiness. `status.sh` reports non-secret runtime, image, port, mount, state, and HTTP details. `verify.sh` checks runtime, image, volume, container, privilege, mounts, token isolation, port binding, and readiness.

The restart policy controls what the runtime does after a process failure and, depending on runtime service availability, after a daemon restart. It does not by itself guarantee rootless containers start after a host reboot. Reliable rootless Podman boot startup normally requires a generated/managed systemd user unit (or Quadlet), an enabled user unit, and user lingering so the user manager runs without login. Phase 01 does not enable lingering or system services.

## GitHub connectivity

`python3 scripts/github-check.py` performs GET-only GitHub REST requests, `git ls-remote`, and a temporary bare clone. It uses a temporary askpass helper for a configured PAT, disables prompts, refuses HTTP redirects, and removes its temporary files. It never tests writes. Repository push/admin metadata is only an indication—not proof—that the PAT, branch rules, or account can perform a write.

Future development commonly needs Contents (read/write) for branches and commits, Pull requests (read/write) for PR creation, Issues (read/write) for issues, Actions/Workflows permissions for workflow changes, and Administration for repository settings or some branch rules. Grant the minimum fine-grained PAT permissions needed for the specific phase.

## Persistence, backup, and pinning

Treat `/data` as sensitive. Stop Kandev and make a runtime-supported volume backup before upgrades; copying only the SQLite main file while WAL writes are active is not a complete backup. A container rollback does not roll back database migrations.

For reproducibility, replace `latest` with a release tag in `KANDEV_VERSION`, or set `KANDEV_IMAGE` to the inspected immutable reference such as `ghcr.io/kdlbs/kandev@sha256:<digest>`. Re-run `install.sh`; it will preserve existing data and will not replace a running container. Configuration drift is reported for manual review.

## Troubleshooting and limitations

- `No functional rootless Podman or Docker runtime found`: run `podman info` or `docker info` as the current user and fix host access; an explicitly selected runtime never falls back silently.
- `port ... already in use`: choose another `KANDEV_PORT` or stop the unrelated listener. Existing Kandev containers are never replaced automatically.
- Readiness failure: inspect the sanitized tail printed by `start.sh`, then use `<runtime> logs kandev` locally if deeper inspection is safe.
- Kandev's default container currently has experimental authentication disabled. Keep loopback binding unless an authenticated TLS reverse proxy or trusted private network is intentionally configured.
- This phase does not configure agents, mount a runtime socket, enable reboot services, or exercise GitHub writes.

The next phases can add reviewed Kandev application configuration, backup automation, systemd/Quadlet startup, pinned upgrade procedures, and explicitly authorized agent workflows.
