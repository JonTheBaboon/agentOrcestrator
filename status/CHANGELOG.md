# Changelog

## [Unreleased]

### Added

- Rootless Podman-first lifecycle scripts for Kandev installation, start, stop, restart, status, and verification.
- Safe dotenv configuration with documented defaults and GitHub PAT aliases.
- Read-only GitHub REST and Git transport capability evaluation.
- Persistent `/data` volume management, official readiness polling, drift reporting, and runtime association.
- Phase 01 documentation, agent conventions, and [installation report](phase-01-installation-report.md).
- Authenticated GitHub access and initial-push preflight documented in the [Phase 01.1 report](phase-01.1-github-verification-report.md).

### Changed

- Restricted the existing empty `.env` file to owner-only permissions.
- Published the initial Kandev implementation to `main` and verified the matching remote commit hash.

### Fixed

- Prevented stopped Podman containers from producing a false port-binding drift warning by inspecting the saved binding.

### Security

- Ignored dotenv variants and logs while retaining the placeholder example.
- Kept GitHub credentials out of container configuration, command arguments, generated reports, and Git remotes.
- Defaulted host exposure to `127.0.0.1` and prohibited privileged/runtime-socket mounts in the implementation.

### Known Limitations

- Rootless reboot startup and system lingering are documented but intentionally not enabled.
- Phase 01.1 initially encountered HTTP 403 for Git receive-pack. A subsequent PAT check succeeded with HTTP 200 and a valid service advertisement.
- See the Phase 01 report for host runtime and validation limitations.
