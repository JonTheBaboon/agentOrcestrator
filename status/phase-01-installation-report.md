# Kandev Phase 01 – Installation and Verification Report

## Executive Summary

Phase 01 is operational. The repository now provides idempotent rootless-Podman-first installation and lifecycle management, persistent named storage, safe configuration parsing, security verification, read-only GitHub capability evaluation, and operator documentation. Kandev is running and ready at `http://127.0.0.1:38429` with one container and one persistent volume.

The result is **SUCCESS WITH LIMITATIONS**: no GitHub PAT was available because the existing `.env` file was empty, the remote repository was empty, ShellCheck was not installed, and Podman reports a host-level deprecated BoltDB database driver warning.

## Environment

Detected on 2026-12-25 (Europe/Stockholm):

| Item | Finding |
|---|---|
| Operating system | Ubuntu 26.04.1 LTS |
| Architecture | x86_64 / amd64 |
| User | Non-root workstation account |
| Repository filesystem | Sufficient space available at discovery |
| Git | 2.53.0 |
| Bash | 5.3.9 |
| Python | 3.14.4 |
| Podman | 5.7.0, rootless, Netavark |
| Docker CLI | 29.1.3; its default endpoint resolves to the user Podman service, not an independent Docker Engine |
| ShellCheck | Not installed |
| Branch | `main`; no local commits |
| Origin | GitHub repository `JonTheBaboon/agentOrcestrator` (credential-free HTTPS URL) |
| Initial working tree | `.gitignore` untracked; no staged files |
| Initial Kandev state | No container, no `kandev-data` volume, no TCP 38429 listener |

The managed execution sandbox could not access the user's Podman runtime directory or netlink. Host-level runtime checks were therefore executed with explicit approval. This was an execution-environment restriction, not a Podman failure.

## Implementation Summary

| Path | Purpose |
|---|---|
| `.gitignore`, `.env.example` | Secret/log/cache exclusions and placeholder-only settings |
| `README.md` | Architecture, configuration, lifecycle, backup, security, and troubleshooting guide |
| `AGENTS.md` | Conventions and data/secret protection rules for future agents |
| `scripts/lib/common.sh` | Safe dotenv parsing, validation, runtime association, logging, inspection, and readiness helpers |
| `scripts/install.sh` | Idempotent image pull/inspection and named-volume preparation |
| `scripts/start.sh`, `stop.sh`, `restart.sh` | Non-destructive lifecycle and readiness management |
| `scripts/status.sh`, `verify.sh` | Non-secret status output and security/operational checks |
| `scripts/github-check.py` | GET-only GitHub REST and temporary read-only Git transport checks |
| `config/README.md` | Reserved configuration scope without an invented Kandev schema |
| `status/runtime` | Persisted runtime association (`podman`) |
| `status/CHANGELOG.md` | Phase changes and limitations |
| This report | Evidence, capability matrix, test results, and assessment |

## Architecture

```mermaid
flowchart LR
    Browser[Local browser] -->|127.0.0.1:38429| K[Kandev container\nrootless Podman]
    K -->|/data| V[(kandev-data volume)]
    Scripts[Lifecycle scripts] --> P[Rootless Podman 5.7]
    P --> K
    GH[github-check.py] -->|HTTPS GET only| API[GitHub REST API]
    GH -->|ls-remote / temporary bare clone| Origin[GitHub origin]
```

No repository/home directory, privileged mode, host network, runtime socket, or GitHub credential is attached to the container. Only the official Kandev image, loopback port binding, restart policy, and named `/data` volume are configured.

## Container Runtime Evaluation

Podman 5.7.0 is functional as the current user, runs rootless, uses Netavark, and supports named volumes. It was selected according to the required priority and recorded in `status/runtime`. The Docker CLI is installed but points at the Podman-compatible user socket, so it was not treated as an independent fallback installation.

Podman repeatedly warns that its existing BoltDB database driver is deprecated and advises migration to SQLite. Phase 01 did not modify the user's runtime storage or system configuration. Rootless automatic startup after reboot is also not guaranteed by `--restart=unless-stopped`; a future phase should assess a systemd user unit/Quadlet and lingering.

## Installation Results

| Item | Result |
|---|---|
| Runtime | Rootless Podman 5.7.0 |
| Image | `ghcr.io/kdlbs/kandev:latest` |
| Image ID | `b700e871a89d88a98c79701f826a8e4816c86a4673b359e7243eeb3a05d69d57` |
| Repo digests | `sha256:4e5a6a1a3080d7ab0f9657ae9722cd80afc49ac5176ae8f5052e18a2d197dd7a`; `sha256:5a59549cf7132d4548cb1cc53563dbad9614ca5e220ae96be7688ab5d5350353` (manifest/platform references reported by Podman) |
| Container | `kandev`, running |
| Volume | `kandev-data` mounted at `/data` |
| Port | `127.0.0.1:38429` → container TCP 38429 |
| Application | `http://127.0.0.1:38429` |
| Readiness | PASS through official `GET /ready` |
| Restart policy | `unless-stopped` |
| Persistence | PASS across stop/start and restart; unique test marker removed afterward |

Running installation twice reused the image and volume. Running start twice retained exactly one container. Stop was idempotent, subsequent start and restart became ready, and the final installation was left running.

## GitHub Connectivity

The repository `.env` file existed but was zero bytes, so it contained neither the stated PAT nor any detectable configuration variable. It was ignored, was not tracked, did not occur in available local Git history, and was tightened from mode `0664` to `0600`. No token was used or exposed.

The credential-free origin points to `JonTheBaboon/agentOrcestrator`. Contrary to the project context, GitHub currently reports this repository as **public**, not private. The remote has a `main` default branch but no commits or root contents. Public metadata and several list endpoints were accessible. Git transport succeeded through public access; it does not demonstrate PAT or stored-credential access.

## GitHub Capability Matrix

| Capability | Result | Evidence | Limitations |
|---|---|---|---|
| Authentication | NOT TESTED | No PAT was present | Unauthenticated `GET /user` was rejected as expected |
| Read repository metadata | VERIFIED | `GET /repos/JonTheBaboon/agentOrcestrator` | Public access, not PAT access |
| Read repository contents | UNKNOWN | Root contents returned no demonstrable listing | Remote repository is empty |
| List branches | VERIFIED | Branch-list GET succeeded | Empty result is valid for this remote state |
| Read commit history | UNKNOWN | No commit listing was available | Remote repository is empty |
| Clone repository | VERIFIED | Non-interactive `ls-remote` and temporary bare clone succeeded | Public access; no PAT configured |
| Read pull requests | VERIFIED | Pull-request list GET succeeded | Public read access |
| Read issues | VERIFIED | Issue list GET succeeded | Public read access |
| Read GitHub Actions workflows | VERIFIED | Workflow-list GET succeeded | Public metadata only |
| Read branch protection information | DENIED | Protection GET returned an authorization denial | No authenticated token/admin permission |
| Create branches | UNKNOWN | No write operation attempted | Repository, token, and rules all matter |
| Push commits | UNKNOWN | No write operation attempted | Push metadata unavailable and no token present |
| Create pull requests | UNKNOWN | No write operation attempted | Intentionally excluded |
| Create issues | UNKNOWN | No write operation attempted | Intentionally excluded |
| Modify workflows | UNKNOWN | No write operation attempted | Workflow scope cannot be inferred |
| Modify repository settings | UNKNOWN | No write operation attempted | Administration permission cannot be inferred |

Future phases should use a fine-grained PAT scoped only to this repository. Typical needs are Contents read/write for branch and file changes, Pull requests read/write, Issues read/write, Workflows/Actions permissions for workflow changes, and Administration only for explicitly authorized repository settings or applicable branch rules. Actual writes must still account for repository rules and branch protection.

## Test Results

| Test ID | Test | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| SEC-01 | `.env` ignored/untracked/history scan | No exposure | Ignored; untracked; absent from local history | PASS |
| SEC-02 | `.env` values not displayed and permission restricted | Owner-only | Empty file, mode `0600` | PASS |
| STA-01 | Bash syntax | All scripts parse | `bash -n` exit 0 | PASS |
| STA-02 | Python syntax | Checker compiles | `py_compile` exit 0 | PASS |
| STA-03 | Executable permissions and help | All executables usable | Mode `0755`; all help checks exit 0 | PASS |
| STA-04 | ShellCheck | No findings | Tool not installed | SKIP |
| STA-05 | Ignore rules | Required files ignored | `.env`, variants, logs, pycache matched | PASS |
| STA-06 | Whitespace validation | No errors | `git diff --check` exit 0 | PASS |
| NEG-01 | Invalid runtime | Rejected | Exit 1 before runtime operation | PASS |
| NEG-02 | Invalid port 70000 | Rejected | Exit 1 before runtime operation | PASS |
| NEG-03 | Missing GitHub token | Safe read-only behavior | No token sent; capabilities qualified | PASS |
| INS-01 | Rootless runtime detection | Select Podman | Podman 5.7.0, rootless/Netavark | PASS |
| INS-02 | Pull and inspect official image | Image and digests available | ID and two repo digests recorded | PASS |
| INS-03 | Named volume creation | `kandev-data` exists | Created and inspected | PASS |
| INS-04 | Installation rerun | No duplicate/reset | Existing image and volume reused | PASS |
| RUN-01 | Initial start/readiness | Running and `/ready` 200 | Ready after transient startup responses | PASS |
| RUN-02 | Repeated start | No duplicate container | Existing running container reused | PASS |
| RUN-03 | Stop twice | Graceful and idempotent | Stopped, then already-stopped success | PASS |
| RUN-04 | Start after stop | Ready | `/ready` succeeded | PASS |
| RUN-05 | Restart | Ready | `/ready` succeeded | PASS |
| RUN-06 | Persistence marker | Survives cycles, then removed | Marker survived start/restart and was removed | PASS |
| RUN-07 | Security/mount verification | Policy satisfied | Unprivileged; `/data`; no sockets/token | PASS |
| RUN-08 | Localhost exposure | Loopback only | `127.0.0.1:38429` | PASS |
| GH-01 | REST read checks | Evidence-based matrix | Public capabilities recorded above | PASS |
| GH-02 | PAT authentication | Authenticated user/rate metadata | No PAT existed | BLOCKED |
| GH-03 | Read-only Git transport | No prompts/writes | Public `ls-remote` and temporary bare clone succeeded | PASS |
| NEG-04 | Unavailable registry | Clean failure | Not induced to avoid unnecessary network load | SKIP |
| NEG-05 | HTTP startup timeout | Clean failure | Not induced against the healthy installation | SKIP |

## Security Review

- `.env` is ignored, untracked, absent from available history, empty, and mode `0600`. `.env.example` contains placeholders only.
- Configuration is parsed as data; scripts never source `.env`, use `eval`, or put a token in command arguments.
- GitHub credentials are never passed to Kandev. The checker only targets `https://api.github.com`, refuses redirects, uses GET, and uses a temporary askpass helper for a future configured PAT.
- Kandev binds only to loopback. This is important because current upstream documentation states that the default container has no enabled multi-user login/API authorization boundary.
- The container is unprivileged, does not use host networking, and mounts neither the repository, home directory, Docker socket, nor Podman socket.
- The named volume contains sensitive application state and may eventually contain CLI credentials; backups must be protected and database-consistent.

## Issues and Resolutions

1. The managed sandbox initially made Podman appear unavailable because its user runtime directory and netlink were inaccessible. Approved host-level checks established that rootless Podman is functional.
2. The prompt stated that `.env` contained a PAT, but the file was empty. GitHub PAT authentication was correctly marked blocked and no credential was fabricated.
3. The prompt described a private repository, while GitHub reports the origin as public. Results are explicitly attributed to public access.
4. An early stopped-container start emitted a false port-drift warning because `podman port` only described live forwarding. Drift detection was changed to inspect the saved `HostConfig.PortBindings` record.
5. Podman warns about its deprecated BoltDB store. The warning is documented; no system-wide migration was attempted.

## Upstream Documentation Review and Differences

Current Kandev documentation confirms the image, `/data` volume, loopback publication, `unless-stopped` example, and official `/ready` endpoint used here. It additionally clarifies that the base image briefly starts as root to repair `/data` ownership before dropping to UID 1000, and that experimental authentication is disabled by default. The implementation therefore verifies container-level `Privileged=false` and retains loopback exposure rather than claiming the image process never initially has UID 0.

The current image includes persistent `/data/home` and other runtime directories beyond only the SQLite database/worktrees described in the original specification. Those paths may contain credentials later and are treated as sensitive. The documentation also recommends immutable image pinning; this report records the resolved digest while the default remains the requested moving `latest` tag.

Official references consulted: [Kandev Docker guide](https://kandev.ai/docs/docker), [Kandev documentation](https://kandev.ai/docs/), [Kandev source repository](https://github.com/kdlbs/kandev), [Podman documentation](https://docs.podman.io/), [Docker documentation](https://docs.docker.com/), and [GitHub REST documentation](https://docs.github.com/en/rest).

## Remaining Limitations

- PAT authentication and token-scoped permissions remain unverified until a valid token is supplied through `.env` or the environment.
- Remote contents and commits cannot be demonstrated while the remote repository is empty.
- Rootless reboot startup is not configured; no user service or lingering was enabled.
- ShellCheck was unavailable. Bash syntax and runtime tests passed, but ShellCheck should be added to a future host toolchain review.
- The Podman BoltDB-to-SQLite migration requires a separately reviewed host-maintenance task.
- The moving `latest` tag is not fully reproducible; pin one recorded digest or an upstream release tag after selecting an upgrade policy.

## Recommended Next Steps

1. Decide whether the GitHub repository should remain public; the current visibility differs from the stated private-project intent.
2. Place a least-privilege fine-grained PAT in the ignored `.env` only if PAT-based checks are required, rerun `github-check.py`, and revoke any token suspected of prior exposure.
3. Pin a reviewed release tag or immutable digest and document upgrade/rollback backups.
4. Plan a volume backup/restore test before adding agent credentials or valuable worktrees.
5. In a separately authorized host-maintenance phase, assess Podman's SQLite migration and a systemd user/Quadlet plus lingering for reboot startup.
6. Keep additional agents, runtime socket access, workflows, and GitHub writes out of scope until explicitly requested.

## Final Assessment

**SUCCESS WITH LIMITATIONS**

Execution completed on 2026-12-25 at approximately 21:00 CET (Europe/Stockholm). The new installation is running and ready. Limitations concern unavailable PAT evidence, an empty remote, missing ShellCheck, host Podman storage deprecation, and intentionally deferred reboot automation—not the core Kandev service.
