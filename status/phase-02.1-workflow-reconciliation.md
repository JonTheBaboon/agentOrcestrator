# Phase 02.1 – Workflow reconciliation

Date: 2026-12-27. Verified against live Kandev v0.110.0.

## Installed definitions

All three workflows were created in Default Workspace using the profile-bound import API. Live API exports and step-ID lists were compared with local definitions. All active steps bind the enabled `codexMainModell` profile. The original Development workflow retained its existing ID. The workspace contained zero tasks throughout the live provisioning and update checks.

| Workflow | Desired and actual ordered steps | Verification |
|---|---|---|
| Quickfix | Backlog → Investigation → Implementation → Review → Pull Request → Approval → Done | 7/7 steps, 4 Codex bindings, exact normalized comparison |
| Feature Development | Backlog → Specification → Plan Approval → Implementation → Testing → Code Review → Rework → Pull Request → Approval → Done | 10/10 steps, 6 Codex bindings, exact normalized comparison |
| DevOps | Backlog → Analysis → Plan Approval → Implementation → Validation → Security Review → Pull Request → Approval → Done | 9/9 steps, 5 Codex bindings, exact normalized comparison |

Backlog is the start step. Backlog, Plan Approval, Approval and Done have no direct agent profile and are absent from the agent command panel. All transitions are manual and no automatic start, remote write, merge or deployment events are configured. Review, Code Review and Security Review use fresh `new` session-start policy. Session end behavior is `park`, the installed version's default. Done is the only step with completion-on-entry. Operators route failed reviews back to Implementation or Rework and repeat review before advancing to Pull Request. Conditional rework uses a manual choice because the portable Kanban definition does not encode a verified pass/fail conditional transition. Human approval is represented as an attended gate rather than a hard backend permission restriction.

## Version-specific API

All routes below are under `/api/v1`, with loopback transport and version checking. The adapter uses the existing workspace and profile IDs returned by Kandev.

| Method and route | Use |
|---|---|
| `GET /workspaces` | Resolve exact workspace |
| `GET /agents` | Resolve enabled agent profiles and portable descriptors |
| `GET /workspaces/<id>/workflows` | Inventory and collision check |
| `POST /workspaces/<id>/workflows/import/preview` | Non-mutating YAML validation and exact direct profile match with profile revision |
| `POST /workspaces/<id>/workflows/import` | Browser-style JSON envelope containing YAML and explicit `step_profile_bindings` with matched IDs/revisions |
| `GET /workflows/<id>/export` | Actual portable YAML and pre-update backup |
| `GET /workflows/<id>/workflow/steps` | Actual step identities and profile bindings |
| `GET /workflow/steps/<id>` | Fresh step observation before mutation |
| `PUT /workflow/steps/<id>` | Sparse JSON fields for supported in-place changes; omitted fields preserved |
| `GET /workspaces/<id>/tasks?workflow_id=<id>&include_archived=true&include_ephemeral=true&page_size=100&page=<n>` | Paginated visible task membership and step associations |
| `GET /tasks/<id>/sessions` | Defer for nonterminal or unknown session states |
| `GET /features`, `GET /workspaces/<id>/agent-projects`, `GET /workspaces/<id>/automations/export` | Additional guard for task types omitted from the ordinary task inventory |

Source also exposes workflow creation and field updates (`POST /workspaces/<id>/workflows`, `PATCH /workflows/<id>`), step creation (`POST /workflow/steps`) and step reorder (`PUT /workflows/<id>/workflow/steps/reorder`). These structural operations were deliberately excluded from automated updates. V0.110.0 step model and update request have no step description field. Import skips an existing name; it is never an update operation. The explicit profile binding path validates all retained steps before persistence and attempts rollback of newly created rows on runtime failure, but rollback itself may fail. Each import is for one workflow only, with durable intent and post-import verification.

Matching source: [workflow service](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/workflow/service/service.go), [profile-bound import implementation](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/workflow/service/import_profile_selection.go), [HTTP handlers](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/workflow/handlers/handlers.go), [step update controller](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/workflow/controller/controller.go), and [portable format](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/workflow-import-export.md).

## Reconciliation policy and evidence

- Stable local workflow ownership is the configuration filename stem mapped to actual workspace/workflow IDs, with a second ownership marker and a step-name-to-ID mapping. Existing same-name unmapped workflows are collisions, even when their descriptions match. Mapped missing, renamed, replaced or structurally changed workflows are deferred.
- State is stored in ignored `status/workflow-runtime/mappings.json` with a local lock. Timestamped pre-update backups under ignored `status/backups/workflows/` contain actual portable YAML, workflow/step IDs and visible task associations. Directories are mode `0700`, files `0600`. The backups are configuration evidence, not a way to restore database IDs or task history by import.
- Three initial imports succeeded, but strict export comparison initially found the differing session-end default (`park` rather than the adapter's initial assumption of `complete`). The observed IDs were recorded, the adapter default was corrected against matching upstream normalization, and `--apply --recover` verified and adopted the existing complete definitions. No duplicate imports were made.
- An actual subsequent Implementation prompt change updated one step per workflow using the sparse step API. All three updates passed export, profile, workflow/step ID and task membership verification. Startup then applied actual Code Review and Security Review prompt changes in place, after fixing the feature-disabled Agent Projects 404 by checking the public feature flag. Repeated apply/status reported all three `UNCHANGED`.
- Live changes were made in a workspace with no tasks. Fixture tests verified preservation of an existing task association and deferral when its session was running. The API has no multi-step atomic transaction or public version fence spanning task activity. The adapter checks visible task and session state and current step data before each mutation, and defers when automation or enabled Agent Projects could conceal task state. Operators should avoid concurrent edits and launches during apply. Unknown task state, unsupported structural changes and partial creates require inspection.
- The adapter never issues a DELETE, starts a task or uses SQLite directly. Partial create records include observed IDs and portable state where readable; `--apply --recover` can recognize a complete verified import. Partial updates retain their backups and resume only after the normal safety checks. There is no blind retry or automatic deletion of partial definitions.

## Operator commands

```bash
python3 scripts/sync-config.py --validate
python3 scripts/sync-config.py --dry-run
python3 scripts/sync-config.py --apply
python3 scripts/sync-config.py --status
python3 scripts/sync-config.py --export
```

See [local configuration instructions](../config/README.md) for recovery, supported changes and manual migration policy.
