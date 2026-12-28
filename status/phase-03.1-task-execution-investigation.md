# Phase 03.1 task execution investigation

## Confirmed observations

Read-only task, session, transition and turn-change APIs, filtered container logs, and Git worktree metadata were inspected on the installed v0.110.0 service. Private identifiers, branch labels and absolute paths are omitted from this public report.

| Observation | Evidence |
|---|---|
| Initial position was Backlog | Human `task_created` transition at 14:14:35 UTC on 2026-12-28 |
| Agent launched at creation | Primary session origin `task_initial`, session start at 14:14:35 UTC, first turn started within the same second; container logs record task creation, preparation and agent start |
| Description submitted immediately | First user message at 14:14:39; submission metadata `accepted`, content matches task description, `plan_mode=false`; dispatched and accepted at 14:14:43 |
| No automatic workflow entry event caused the initial run | All seven live Quickfix steps had empty events at inspection; transition history contains creation and a later human manual move |
| Investigation entry occurred later | Manual move at 14:28:18 UTC, after the first turn ended at 14:15:14 |
| Runtime and board position differ | Task state `REVIEW`, board position Investigation, single session `WAITING_FOR_INPUT`, one completed turn and 12 messages |
| Recorded initial turn changes | Complete change set, one repository, five files, 23 additions and zero deletions |

The first turn's file-change API and read-only Git status identify the same five files:

- `README.md` (modified)
- `docs/README.md` (untracked)
- `docs/architecture/README.md` (untracked)
- `docs/decisions/README.md` (untracked)
- `docs/requirements/README.md` (untracked)

The task worktree is dirty. The persistent repository clone has its `main` checkout and exactly one linked task worktree for this repository. Git worktree inventory and reflog confirm the original reported task branch was renamed to the branch later reported by Quick Chat. The original ref no longer exists, and both reports refer to the same task checkout. The worktree remains at the bootstrap commit. No branch or files were changed by this investigation.

## Root cause and boundaries of evidence

The matching v0.110.0 source implements the Start task UI action as `start_agent=true` and `state=IN_PROGRESS`; creation with an explicit step honors that step. `eligibleInitialCreatePrompt` permits the task description to be dispatched during creation when the step is explicit and the description is nonempty. The accepted initial submission, initial session origin and timing match that explicit creation/start path. This explains why Backlog did not prevent the agent from beginning work. The exact browser click and request body were not retained, so the specific UI gesture is inferred. No evidence supports opening the task or a workflow event as the first trigger. Session metadata reflecting a later workflow switch must be interpreted alongside the original turn and transition history.

The task-open ensure-session path can prepare a session and may auto-start on eligible steps. The backend checks the step's auto-start event for `session_open`/automatic activation; explicit Start can bypass that gate. An existing session in `WAITING_FOR_INPUT` remains resumable even if the workflow position or task state appears idle. Agent turn completion and workflow movement are separate; an automatic transition requires configured actions. See the [automation report](phase-03.1-workflow-automation.md) for the creation procedure and source references.

## Preservation

After guarded reconciliation and startup, the task remains in Investigation, state `REVIEW`, with its original single `WAITING_FOR_INPUT` session and one turn. Quickfix was deferred. No task, session, branch, worktree or development source modification was initiated during Phase 03.1.
