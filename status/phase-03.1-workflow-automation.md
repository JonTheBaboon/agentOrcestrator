# Phase 03.1 workflow automation

All arrows below represent human manual board movement. A role in parentheses has one `on_enter: auto_start_agent` action. Human steps have no agent assignment or agent events; Done has `complete_task_on_enter: true`.

```mermaid
flowchart LR
  B[Backlog] --> I[Investigation / Analyst]
  I --> D[Implementation / Developer]
  D --> R[Review / Reviewer, fresh]
  R -->|PASS| P[Pull Request / Publisher]
  R -->|CHANGES_REQUIRED| D
  P --> A[Approval]
  A --> Z[Done]
```

```mermaid
flowchart LR
  B[Backlog] --> S[Specification / Analyst, plan mode]
  S --> PA[Plan Approval]
  PA --> I[Implementation / Developer]
  I --> T[Testing / Tester]
  T --> R[Code Review / Reviewer, fresh]
  R -->|CHANGES_REQUIRED| W[Rework / Developer]
  W --> T
  R -->|PASS| P[Pull Request / Publisher]
  P --> A[Approval]
  A --> Z[Done]
```

```mermaid
flowchart LR
  B[Backlog] --> N[Analysis / Analyst]
  N --> PA[Plan Approval]
  PA --> I[Implementation / Developer]
  I --> V[Validation / Tester]
  V --> R[Security Review / Reviewer, fresh]
  R -->|CHANGES_REQUIRED| I
  R -->|PASS| P[Pull Request / Publisher]
  P --> A[Approval]
  A --> Z[Done]
```

| Workflow | Live reconciliation | Desired automated steps |
|---|---|---|
| Quickfix | DEFERRED, existing resumable session | Investigation, Implementation, Review, Pull Request |
| Feature Development | UPDATED then UNCHANGED, 10 mapped steps | Specification, Implementation, Testing, Code Review, Rework, Pull Request |
| DevOps | UPDATED then UNCHANGED, 9 mapped steps | Analysis, Implementation, Validation, Security Review, Pull Request |

Source and portable imports contain the desired definitions for all three. Specification enables plan mode before auto-start and disables it on exit; plan mode depends on the supported Kandev planning integration. All review steps use `profile_session_start_policy: new`; parked sessions and explicit previous-step evidence in prompts allow subsequent steps to retrieve findings. No `on_turn_complete` action is configured. No automated advancement, merge or deployment is configured.

## Creating an inactive task

1. Open the Kandev task creation dialog and select the intended workflow, repository and Backlog (if the step selector is shown). Keep Plan Mode off for inactive creation.
2. Enter the task title and description. Open the dropdown beside **Start task** and choose **Create without starting agent**.
3. Confirm Backlog, and check that the task has no agent turn before progressing. Session/workspace preparation can still occur.
4. Manually move the task to the first automated step when ready. Review the selected agent and role prompt, and wait for its results before manually advancing.

Settings → Preferences → Task Behavior → Tasks → **Prevent auto-start on open** was enabled and verified through the supported user settings API. It reduces automatic restarts on opening a task, with scope determined by task/session state. No persistent preference was found that makes Create without starting agent the universal default; Backlog remains the workflow start step. Explicit Start with a chosen Backlog can launch an agent anyway. Without an explicit step, Start task resolves the first step with `auto_start_agent`, so the desired workflows select Investigation, Specification and Analysis respectively. Live Quickfix still has its previous configuration until the deferred update is safe. Backlog is an idle workflow step with a UI operating procedure; it is not an absolute execution lock.

## Publication boundary

The portable v0.110.0 events schema cannot predicate `auto_start_agent` on the origin of entry. Explicit creation in Pull Request or other eligible launch paths can launch the publisher. The publication prompt fails closed unless task history confirms the latest entry was a human manual move and the most recent required review is PASS. It also checks the dedicated branch, reviewed changes, existing commits and open PR, requires network approval when necessary, and never authorizes merge or deployment. This is a prompt-level authorization check; the installed API does not enforce a per-step GitHub write ACL or a manual-entry-only agent launch. If strict enforcement is required, disable Pull Request auto-start and explicitly initiate publication after the human move. No publication was tested against GitHub.

## Version-matched compatibility

Verified against the installed version and [v0.110.0 upstream source](https://github.com/kdlbs/kandev/tree/v0.110.0):

- `apps/backend/internal/workflow/models/models.go` defines on_enter, on_exit, on_turn_complete and the supported action types, including auto-start, plan-mode enable/disable, context reset and session mode selection. Automatic transition actions exist but are deliberately excluded.
- `apps/backend/internal/task/service/service_tasks.go` resolves explicit steps, auto-start steps and workflow start steps. `apps/backend/internal/task/handlers/task_http_handlers.go` governs initial description submission.
- `apps/web/components/task-create-dialog-helpers.ts` and the task creation dialog implement Start task and Create without starting agent. `use-ensure-task-session.ts` and backend `session_launch.go` govern task-open activation.
- `apps/backend/internal/orchestrator/workflow_callbacks.go` dispatches entry/exit/completion events. `event_handlers_workflow.go` handles session modes; changing a running session's mode is best-effort, so restricted profile defaults are preferred. Fresh review sessions use the existing supported session lifecycle policy.
- [Portable workflow format](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/workflow-import-export.md) and live export were used for configuration and verification.

Agent execution and ordinary transition dispatch were evaluated through source and isolated fixtures. No live task was created or launched to prove agent behavior.
