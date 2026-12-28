# Phase 03.1 implementation report

Completed on 2026-12-28 against Kandev v0.110.0. All infrastructure changes are left uncommitted for operator review. No development task or remote Git operation was initiated.

## Results

| Item | Result |
|---|---|
| Existing task execution investigation | PASS, initial explicit creation/start path established by metadata and source; exact UI click inferred |
| Local configurations and profile-bound portable exports | PASS, three desired workflow definitions validated |
| Restricted native profiles | PASS, five created and verified; retry created zero |
| Task-open safety preference | PASS, enabled and read back |
| DevOps | PASS, five steps updated in place, nine mapped IDs verified, subsequent reconciliation UNCHANGED |
| Feature Development | PASS, six steps updated in place, ten mapped IDs verified, subsequent reconciliation UNCHANGED |
| Quickfix | DEFERRED, existing session WAITING_FOR_INPUT; four desired step updates remain local |
| Installation verification | PASS, zero failures, service ready |
| Existing task preservation | PASS, Investigation, REVIEW, original single session, one turn and dirty worktree preserved |

## Implementation

`config/workflows/*.yaml` declares ordered entry/exit automation, while role prompts and `config/agents/assignments.json` define task behavior and restricted profiles. Portable exports reflect the desired configuration. `scripts/sync-config.py` validates supported actions and modes, resolves verified profile identities, creates the additional profiles only through the explicit provisioning command and uses the existing in-place step update API. It protects backups and IDs, checks tasks before each update and verifies exported definitions, step IDs and existing task associations afterward. Unexpected event triggers/actions and unrelated context-reset or mode-setting actions defer updates. Existing active-session protection includes resumable sessions and incomplete inventory. No workflows or steps were recreated or deleted.

The initial profile provisioning request encountered HTTP 403; the matching upstream source identifies the per-boot settings interlock delivered in the normal settings app-state response. The adapter now supplies that header on profile creation and the subsequent live request succeeded. The interlock is never stored in configuration or output. The original authenticated profile and credentials are preserved.

## Validation evidence

| Check | Result |
|---|---|
| `python3 -m unittest discover -s tests -v` | PASS, 12 isolated tests: profiles, event updates, identities, task associations, active protection, partial updates, startup/lifecycle and creation-model simulation |
| `python3 scripts/sync-config.py --validate` | PASS |
| `python3 scripts/sync-config.py --dry-run` and `--export` | PASS, preview identified pending step updates and generated all three exports |
| `python3 scripts/sync-config.py --apply` and `--status` | PASS for DevOps and Feature Development, DEFERRED for Quickfix (expected nonzero reconciliation status) |
| `./scripts/start.sh --no-pull --no-browser --no-agent-check` | PASS, already-running container, same reconciliation result and expected warning, task still has one turn |
| `./scripts/verify.sh` | PASS, zero failures including readiness, container privilege, volume, loopback and token isolation |
| Bash syntax and Python compilation | PASS |
| ShellCheck | SKIP, unavailable on host |
| `git diff --check` and changed-file secret/locator inspection | PASS |

Fixture tests simulate ordinary step entry and task creation separately using the version-matched semantics. They exercise configuration-only writes, event preservation on prompt updates, idempotency, fresh review settings, no completion transition, idle human steps, ownership and backups. Live integration confirms in-place API reconciliation, actual exports, identities, restricted profile settings and healthy startup. It does not execute a task, test the sandbox with an agent or publish Git changes. The rootless Podman BoltDB deprecation warning remains a host/runtime limitation.

## Remaining limitations and recovery

- Quickfix has a resumable session in the existing task. Do not resolve the session solely to force synchronization. Once the operator independently finishes or otherwise resolves it, preview and apply the desired configuration using `--dry-run`, `--apply`, and `--status`. Protected backups under the ignored `status/backups/workflows/` and local identity mapping support review and repair. Do not reimport a backup to replace an existing workflow; restore supported fields on existing step IDs after checking task state.
- Native auto-start has no manual-entry-only predicate or per-step GitHub write ACL. Publication requires prompt-level verification of explicit human movement, PASS review, dedicated branch and idempotent commit/push/PR checks. The user must review network approvals. No actual publication or sandbox enforcement was tested.
- Backlog is the start step, and automatic events on it are absent. Explicit Start can override idle behavior; use Create without starting agent. The task-open preference reduces automatic restarts but is not an absolute prohibition.
- The step update API is not atomic across steps. Avoid concurrent operator edits/launches; a partial update is recorded and rechecked against identities, tasks and backups before retry.

Further evidence: [task investigation](phase-03.1-task-execution-investigation.md), [workflow automation](phase-03.1-workflow-automation.md), [agent permissions](phase-03.1-agent-permissions.md).
