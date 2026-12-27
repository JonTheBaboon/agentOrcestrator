# Phase 02.1 – Automated Workflow Provisioning and GitHub Verification

Date: 2026-12-27. Result: **SUCCESS WITH LIMITATIONS**.

## Implementation summary

The pre-existing rootless Podman installation remains ready at `http://127.0.0.1:38429` on v0.110.0. The dedicated Kandev PAT is active and managed workspace Git credentials are selected. The private development repository is registered by provider identity and the existing Worktree executor is the workspace default. The three required workflows were provisioned, their actual configuration and IDs verified, and subsequent real prompt changes applied in place with protected backups. The previously existing Development workflow remains present with its original ID.

The initial clone and task-level HTTPS/worktree checks remain blocked because the target GitHub repository has no branches or commits. The matching source confirms registration itself is intentionally non-cloning; Kandev materializes provider repositories during eligible task/session execution. No new development task, host mount, commit, push or pull request was created. Claude authentication remains pending; Codex handles all active roles.

## Deliverables

- `scripts/sync-config.py`: version-gated validation, dry-run, apply, status, export, ownership mappings, guarded in-place updates, backups and recovery.
- `scripts/start.sh`, `scripts/lib/common.sh`, `.env.example`: `KANDEV_SYNC_MODE=apply` default, optional validate/dry-run/disabled modes, existing startup behavior and non-blocking reconciliation warnings.
- `config/workflows/`, `config/prompts/`, `config/agents/`: corrected boards with human gates, fresh reviews, operator-initiated Pull Request, regenerated portable imports.
- `.gitignore`: excludes timestamped workflow backups and runtime-specific mapping/lock files. Both files and directories use restricted permissions.
- `tests/test_phase02.py`: isolated workflow provisioning and lifecycle regression tests.
- README, configuration guide, changelog, and the two detailed [workflow report](phase-02.1-workflow-reconciliation.md) and [GitHub report](phase-02.1-github-verification.md).

## Validation evidence

| Check | Status | Evidence |
|---|---|---|
| Installed service and agent authentication | PASS | Reused existing rootless Podman container; `/ready` passed; Codex authenticated, Claude warning |
| Existing installation verification | PASS | `verify.sh` 12 PASS results, 0 failures |
| GitHub workspace and managed mode | PASS | Active PAT, managed policy, broker HTTP 204, discovery of private repository |
| Repository registration | PASS | Provider record created, credential-free remote URL, default branch metadata `main` |
| Worktree capability/default | PASS | Existing profile and executor, positive checkout capability probe; selected as default with workspace task count zero |
| Actual clone / task Git HTTPS | BLOCKED | Empty remote and task-time clone mechanism; no task created |
| Missing workflow creation | PASS | Three live imports, 26 total steps; all IDs recorded and live exports matched after recovery |
| Repeated execution / duplicates | PASS | Repeated apply and status showed all three `UNCHANGED`, original Development preserved |
| Safe in-place update | PASS | Five actual step prompt updates across two runs, verified IDs and portable definitions; backups protected |
| Prompt and profile changes, task association, active-session guard | PASS | Isolated fixtures, including an associated task and simulated running session |
| Unmanaged collision, invalid YAML and structural changes | PASS | Isolated fixtures, no unauthorized mutations |
| Partial API failure and backup | PASS | Isolated partial create and interrupted update fixtures; live initial normalization recovery reused actual IDs |
| Offline startup, timeout, dirty/divergent checkouts, Firefox flags | PASS | Isolated startup regression fixtures |
| Startup automatic apply | PASS | Existing container reused; review prompts reconciled, readiness maintained |
| Git whitespace, syntax, secret and permission checks | PASS | Final local audit of 46 project files; runtime mappings and backups owner-only and ignored; ShellCheck unavailable |

Final isolated suite: seven tests passed. Final live apply/status at approximately 15:43 CET reported all three managed workflows `UNCHANGED`, confirmed the original Development ID, zero tasks, the Worktree default, and one registered provider repository without a materialized clone. The final installation check returned 12 PASS results and zero failures.

## Remaining limitations

1. The repository needs an operator-authorized initial commit before a real Worktree task can create a checkout. Actual Git HTTPS transport and write permissions remain unverified. Provider authentication, registration and broker availability are verified.
2. Step descriptions have no field in the installed update API. Structural and transition changes, completion behavior, deleted steps, ambiguous ownership, potentially hidden tasks and active sessions are deferred. The v0.110.0 HTTP step update API has no whole-workflow transaction; protected backups and ID checks support safe recovery but cannot guarantee rollback of all state.
3. Approval gates and rework are attended manual transitions. Actual agent execution, verdict routing and GitHub PR operations were intentionally not exercised. No automatic merge or deployment was configured.
4. Podman continues to report its existing BoltDB deprecation warning. The existing running installation and storage were preserved.

At completion of Phase 02.1 the implementation changes remained local and unstaged for operator review. No source changes were made to the development repository during that phase.
