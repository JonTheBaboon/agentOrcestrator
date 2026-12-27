# Phase 02 – Architecture and Configuration Amendments

## Result

**Completed with limitations**, 2026-12-26. Existing rootless Podman Kandev v0.110.0 is ready at `http://127.0.0.1:38429`. Local workflow definitions, validated imports, startup integration and regression tests are implemented. The original Phase 02 specification was not present among the supplied attachments; the three named workflows use the roles and constraints specified in the amendments.

## Architecture

```mermaid
flowchart LR
  A[Local infrastructure repository] --> S[Startup and local adapter]
  A --> W[Workflow skeletons, prompts, roles]
  W --> E[Portable YAML exports]
  S -->|Read-only metadata and preview| K[Kandev v0.110.0]
  E -->|Operator import or in-place edit| K
  K -->|Dedicated workspace GitHub credentials| G[northernExplorers on GitHub]
  K --> V[(Persistent /data clone and worktrees)]
```

The infrastructure checkout is authoritative. The adapter renders the local sources using the enabled agent profiles in the existing workspace. It uses no GitHub credential, performs no SQLite writes, and never enables native workflow sync. Runtime data remains in `kandev-data`.

## Verified environment and integrations

| Check | Evidence |
|---|---|
| Installed Kandev | `/ready` and CLI both report v0.110.0 |
| Codex | Container executable at `/data/.npm-global/bin/codex`; login status exit 0; `codexMainModell` enabled |
| Claude | Container executable at `/data/.npm-global/bin/claude`; auth status exit 1; `ClaudeMainModell` preserved |
| Worktree executor | API lists type `worktree`, ID `exec-worktree` |
| Development repository | Local checkout origin verified as `https://github.com/JonTheBaboon/northernExplorers.git` |
| Workspace | Default Workspace, one existing Development workflow and zero registered repositories |
| GitHub workspace integration and managed credentials | Supported by matching upstream executor documentation; actual connection state and clone not verified |
| Repository discovery and clone | Deferred until operator connects dedicated PAT; no host working tree mounted |

All active role assignments use Codex. The two independent review roles specify new sessions. Claude can be selected by changing `config/agents/assignments.json` once its corporate authentication restriction is resolved by the operator's organization. No device-registration or authentication changes were attempted.

## Version compatibility and reconciliation

The [v0.110.0 portable workflow documentation](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/workflow-import-export.md) describes the local YAML export, import and non-mutating import preview endpoints. Live GET requests verified workflow listing and YAML export, while preview validation succeeded for all three rendered imports after explicitly supplying version-2 completion fields. The import operation skips existing names and may leave partial new entities after a runtime failure. The [matching service implementation](https://raw.githubusercontent.com/kdlbs/kandev/v0.110.0/apps/backend/internal/workflow/service/service.go) exposes individual workflow creation and step update operations. It creates a workflow before importing its individual steps, confirming the partial-write risk. No documented local atomic update interface guarantees preservation of existing step IDs, tasks and history. The [backend CLI](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/cli.md) documents startup configuration discovery, but no dedicated workflow management command was established. Saved prompts have a separate [portable format](https://kandev.ai/docs/prompt-sync); embedded step prompts suffice for these workflows.

`scripts/sync-config.py` validates all local source files, checks the exact server version, resolves enabled profiles, compares existing portable exports, and previews missing names. It distinguishes missing, unchanged, changed and collision cases, and produces local rendered YAML imports. It deliberately performs no mutation because import is not an update and no safe atomic local reconciliation interface was established. The fallback is manual import of missing workflows and in-place editing of existing workflow definitions. Existing Development and all task associations are preserved. See [configuration instructions](../config/README.md).

## Startup and testing

| Test | Result |
|---|---|
| Bash syntax, Python compilation, local definition validation, Git whitespace | PASS |
| Dirty checkout protection | PASS, live dirty checkout and isolated fixture |
| Pull timeout and divergence | PASS, isolated fixtures |
| Offline startup and missing Claude authentication | PASS, isolated runtime/network failure fixture |
| Browser launch and no-browser flag | PASS, mock executable invoked only when requested |
| Live Firefox startup | PASS, host graphical session available and Firefox launch accepted; browser rendering not independently inspected |
| Workflow preview and generated imports | PASS, live API, all three workflows |
| Unchanged/changed/missing reconciliation | PASS, isolated API fixture |
| Task/manual workflow preservation | PASS, read-only adapter and fixture shows no mutation |
| Live startup without browser | PASS, existing container reused, Codex authenticated, Claude warning, ready |
| Existing `verify.sh` | PASS, 13 checks, zero failures |
| Live workflow creation/update and real task execution | SKIP, manual import fallback |
| Dedicated GitHub connection, discovery and clone | BLOCKED, operator credential required |

The startup update uses bounded `git pull --ff-only` only on a clean main branch with a remote main upstream. A successful update that changes HEAD replaces the running startup process once, reloading the script and defaults with pull disabled. Optional errors do not stop the service. No repository commits or pushes were performed.

## Operator actions

1. Configure the dedicated GitHub PAT manually within the Kandev workspace integration for northernExplorers. Select managed workspace credentials and verify connection, discovery, clone and Worktree selection in the UI. See the [matching executor documentation](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/executors.md).
2. Import the three generated workflow files individually in the Default Workspace and verify the Codex profile mapping. For subsequent changes, edit existing workflows in place and preserve step identities. Follow the [local configuration guide](../config/README.md).
3. Retain Claude configuration until corporate authentication can be completed through the approved organizational process.

No development commit, PR, host repository mount, PAT injection, direct database operation or native GitHub workflow sync was performed.
