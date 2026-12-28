# Changelog

## [Unreleased]

### Added

- Phase 03.1 automatic agent entry events, restricted native Codex profiles, manual approval gates, safe event reconciliation and isolated regression coverage. See the [implementation report](phase-03.1-implementation-report.md).

- Rootless Podman-first lifecycle scripts for Kandev installation, start, stop, restart, status, and verification.
- Safe dotenv configuration with documented defaults and GitHub PAT aliases.
- Read-only GitHub REST and Git transport capability evaluation.
- Persistent `/data` volume management, official readiness polling, drift reporting, and runtime association.
- Phase 01 documentation, agent conventions, and [installation report](phase-01-installation-report.md).
- Authenticated GitHub access and initial-push preflight documented in the [Phase 01.1 report](phase-01.1-github-verification-report.md).
- Phase 02 optional fast-forward update, agent authentication checks, local configuration reconciliation and host browser startup.
- Local Quickfix, Feature Development and DevOps workflow definitions, role prompts, agent assignments and Worktree configuration, plus version-validated portable imports.
- Isolated Phase 02 regression tests and [architecture report](phase-02-architecture-report.md).
- Phase 02.1 provisioning with profile-bound import, persistent local identity mappings, protected backups, safe in-place updates, recovery and startup `KANDEV_SYNC_MODE`.
- Registered the private development repository through Kandev's existing dedicated workspace connection and selected Worktree as workspace default.
- [Phase 02.1 implementation](phase-02.1-implementation-report.md), [workflow reconciliation](phase-02.1-workflow-reconciliation.md) and [GitHub verification](phase-02.1-github-verification.md) reports.

### Changed

- Applied and verified automation to DevOps and Feature Development. Quickfix remains deferred while its existing session is resumable. Enabled the task-open auto-start prevention preference.

- Restricted the existing empty `.env` file to owner-only permissions.
- Installed the revised Quickfix, Feature Development and DevOps workflows, with human approval gates, fresh review sessions and operator-initiated pull requests.

### Fixed

- Prevented stopped Podman containers from producing a false port-binding drift warning by inspecting the saved binding.

### Security

- Ignored dotenv variants and logs while retaining the placeholder example.
- Kept GitHub credentials out of container configuration, command arguments, generated reports, and Git remotes.
- Defaulted host exposure to `127.0.0.1` and prohibited privileged/runtime-socket mounts in the implementation.
- Ignored runtime workflow-ID mappings and backup directories, and protected their permissions.
- Phase 02.2 moved the private development repository locator and runtime association to ignored local configuration, expanded temporary and credential exclusions, and minimized machine-specific details in published reports.
- Phase 02.2 preserved the existing Codex assignment across a profile display-name change using a verified local immutable identity record, and verified all three workflows remained unchanged.
- Bootstrapped the private development repository with technology-neutral README, agent instructions and ignore rules; verified its remote `main` and discovery in Kandev. See the [release report](phase-02.2-release-report.md).

### Known Limitations

- Phase 03.1 publication authorization is prompt-enforced: native auto-start events lack a manual-entry-only predicate and per-step GitHub write ACL. Actual agent sandbox execution and GitHub writes were not exercised.

- Rootless reboot startup and system lingering are documented but intentionally not enabled.
- Phase 01.1 initially encountered HTTP 403 for Git receive-pack. A subsequent PAT check succeeded with HTTP 200 and a valid service advertisement.
- See the Phase 01 report for host runtime and validation limitations.
- Structural workflow changes and ambiguous ownership are deferred. The step update API has no cross-workflow atomic transaction or step-description field.
- The development repository has been bootstrapped on `main`. Actual Kandev task-scoped clone/worktree launch and dedicated PAT write permissions remain pending until an authorized task is initiated. Claude authentication remains pending.
