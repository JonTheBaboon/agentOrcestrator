# Agent instructions

## Purpose and scope

This repository maintains a reproducible, containerized Kandev installation. Phase 01 covers lifecycle management, persistent storage, safe configuration, verification, and read-only GitHub capability checks. Do not broaden a task into configuring AI agents or autonomous remote writes unless a later task explicitly requests them.

## Repository conventions

- `scripts/lib/common.sh` owns shared Bash configuration, runtime detection, logging, and readiness functions.
- Lifecycle commands live in `scripts/`; keep them usable from any working directory and provide `--help`.
- `config/` is reserved for validated Kandev configuration. Do not invent schemas.
- Reports and the changelog live in `status/`. Update `status/CHANGELOG.md` and create or update an appropriate phase report for implementation work.
- Write code comments, documentation, reports, and user-facing messages in English.

## Runtime and storage

Prefer functional rootless Podman, with Docker as the fallback. Respect `status/runtime` once an installation has selected a runtime. Never silently create a parallel installation in another runtime.

The named volume mounted at `/data` contains databases, worktrees, configuration, and potentially credentials. Never delete, reset, replace, or bulk-edit it without explicit authorization and a backup plan. Lifecycle scripts must preserve both the container and volume.

## Configuration and secrets

Configuration precedence is explicit environment variables, repository `.env`, then defaults. Parse `.env` as data; never source it or use `eval`. Preserve the existing `.env`, never print secret values, and never pass GitHub credentials into the Kandev container. Do not mount the repository, home directory, or a container runtime socket.

Keep `.env` and variants ignored while retaining `.env.example`. Remote GitHub writes require explicit authorization within the relevant future task; this is not a permanent ban when a later task clearly authorizes them.

## Coding and validation

Use `set -Eeuo pipefail`, quote expansions, and Bash arrays for commands. Keep scripts idempotent and avoid destructive cleanup. Before delivery run:

```bash
bash -n scripts/*.sh scripts/lib/*.sh
shellcheck scripts/*.sh scripts/lib/*.sh  # when installed
python3 -m py_compile scripts/github-check.py
./scripts/verify.sh
git diff --check
git status --short
```

Review generated files for secrets, confirm executable bits, and record tests as actual PASS, FAIL, WARN, SKIP, or BLOCKED results. Preserve existing configuration, data, changelog entries, and unrelated user changes.
