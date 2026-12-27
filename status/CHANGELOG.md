# Changelog

## [Unreleased]

### Added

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
- Registered the private northernExplorers GitHub repository through Kandev's existing dedicated workspace connection and selected Worktree as workspace default.
- [Phase 02.1 implementation](phase-02.1-implementation-report.md), [workflow reconciliation](phase-02.1-workflow-reconciliation.md) and [GitHub verification](phase-02.1-github-verification.md) reports.

### Changed

- Restricted the existing empty `.env` file to owner-only permissions.
- Installed the revised Quickfix, Feature Development and DevOps workflows, with human approval gates, fresh review sessions and operator-initiated pull requests.

### Fixed

- Prevented stopped Podman containers from producing a false port-binding drift warning by inspecting the saved binding.

### Security

- Ignored dotenv variants and logs while retaining the placeholder example.
- Kept GitHub credentials out of container configuration, command arguments, generated reports, and Git remotes.
- Defaulted host exposure to `127.0.0.1` and prohibited privileged/runtime-socket mounts in the implementation.
- Ignored runtime workflow-ID mappings and backup directories, and protected their permissions.

### Known Limitations

- Rootless reboot startup and system lingering are documented but intentionally not enabled.
- Phase 01.1 initially encountered HTTP 403 for Git receive-pack. A subsequent PAT check succeeded with HTTP 200 and a valid service advertisement.
- See the Phase 01 report for host runtime and validation limitations.
- Structural workflow changes and ambiguous ownership are deferred. The step update API has no cross-workflow atomic transaction or step-description field.
- NorthernExplorers is registered but has no initial commit. Actual authenticated clone/worktree launch and Git write permissions remain unverified. Claude authentication remains pending.
