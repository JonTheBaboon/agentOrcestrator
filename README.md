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

The host publishes `127.0.0.1:38429` to Kandev's internal TCP 38429. The container is not privileged, uses neither host networking nor a runtime socket, and receives no infrastructure GitHub token through its environment. Kandev manages its separately configured workspace connection internally. The official `/ready` endpoint supplies readiness. The named volume preserves the SQLite database, worktrees, tasks, sessions, CLI home, logs, and related runtime state.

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

## Phase 02.1 startup and local workflows

The startup script optionally checks for a fast-forward infrastructure update, checks agent login status, validates the local workflow definitions, compares them with Kandev, and opens Firefox on the host. A failed optional step emits a warning and leaves the ready service running.

```bash
./scripts/start.sh
./scripts/start.sh --no-pull --no-sync --no-browser --no-agent-check
python3 scripts/sync-config.py --validate
python3 scripts/sync-config.py --dry-run
python3 scripts/sync-config.py --apply
python3 scripts/sync-config.py --status
python3 scripts/sync-config.py --export
python3 -m unittest discover -s tests -v
```

The defaults are `KANDEV_AUTO_PULL=true`, `KANDEV_AUTO_SYNC=true`, `KANDEV_SYNC_MODE=apply`, `KANDEV_OPEN_BROWSER=true`, `KANDEV_BROWSER=firefox`, `KANDEV_VERIFY_AGENTS=true`, and `KANDEV_GIT_TIMEOUT=15`. Sync modes are `validate`, `dry-run`, `apply`, and `disabled`. `KANDEV_AUTO_SYNC=false` or `--no-sync` also disables reconciliation. Pull uses existing non-interactive Git credentials and a bounded fast-forward-only update. Dirty, non-main, unavailable, or diverged checkouts preserve their local contents. When an update changes startup files, the script reloads once with pull disabled.

See [local configuration](config/README.md) for the installed Quickfix, Feature Development and DevOps workflows. Reconciliation on v0.110.0 creates missing definitions after profile-bound import preview and updates supported prompt, profile, color, session-policy and safe entry/exit event changes in place. Local runtime mappings establish ownership, and pre-update backups preserve the portable definition and IDs. Review unsupported or structural changes manually. A failed reconciliation leaves the service running.

### Development repository connection

The dedicated fine-grained PAT is connected in Default Workspace and the private development repository is registered. Managed workspace Git credentials are selected and Worktree is the workspace default. Phase 02.2 bootstrapped the development repository's `main` branch. Kandev materializes its persistent clone during the first manually initiated eligible task. The infrastructure `.env` and both host checkouts stay outside the container. Claude authentication may remain pending while Codex handles every active role.

Keep the private repository locator in ignored `config/executors/worktree.local.json`. For another installation, create that file locally with a credential-free HTTPS `repository_url` and restrict it to owner-only permissions. The tracked executor template deliberately leaves the locator blank. See the [release report](status/phase-02.2-release-report.md).

See the [Phase 02.1 implementation report](status/phase-02.1-implementation-report.md), [workflow reconciliation report](status/phase-02.1-workflow-reconciliation.md), and [GitHub verification report](status/phase-02.1-github-verification.md) for evidence and remaining limitations.

## Phase 03.1 workflow execution

Feature Development and DevOps now automatically start restricted Codex profiles on active step entry. Quickfix has the same desired local automation but remains deferred because an existing task session is resumable. All transitions remain manual. Analysis and review use read-only profiles, implementation/testing/publication use workspace-write, and review sessions are fresh. Automatic approval is disabled.

To create an inactive Backlog task, choose the intended workflow, keep Plan Mode off, and select **Create without starting agent** from the dropdown beside **Start task**. Verify that Backlog has no agent turn before progressing. Explicit Start can launch an agent even in Backlog or select the first automated step if no step is selected. The **Prevent auto-start on open** preference is enabled.

Use `python3 scripts/sync-config.py --provision-profiles` to explicitly provision missing restricted profiles, then `--dry-run`, `--apply` and `--status` to reconcile. Ordinary startup does not provision agents or launch tasks. Pull Request entry uses prompt-level validation of manual entry, PASS review and dedicated task branch before publication. Kandev does not expose a manual-entry-only auto-start event predicate or per-step GitHub write ACL.

See the [implementation report](status/phase-03.1-implementation-report.md), [task investigation](status/phase-03.1-task-execution-investigation.md), [workflow diagrams and controls](status/phase-03.1-workflow-automation.md), and [permission report](status/phase-03.1-agent-permissions.md).
