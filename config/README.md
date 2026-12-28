# Kandev configuration

This directory is the local source of truth for Phase 03.1 workflows. Container lifecycle settings are read from the repository `.env` file or the process environment. See `.env.example`.

- `workflows/*.yaml` contains portable workflow skeletons (JSON syntax, which is valid YAML).
- `prompts/*.md` contains the role instructions embedded into the rendered workflows.
- `agents/assignments.json` maps roles to verified restricted Codex ACP profiles and preserves the original profile references. The explicit provisioning command creates missing profiles using the native base model and existing authentication.
- `executors/worktree.json` identifies the target workspace and desired executor/credential policy. It is an operator configuration record rather than an upstream Kandev schema. Keep the actual private repository locator in ignored `executors/worktree.local.json`, containing `{"repository_url": "https://github.com/OWNER/REPOSITORY.git"}` with no credentials. Restrict its permissions to `0600`. The public template intentionally leaves the URL blank.
- `workflows/exports/` contains derived portable imports. Refresh them using `--export` after changing local sources or assignments.

Run `python3 scripts/sync-config.py --validate` offline. PyYAML is required for parsing authored YAML and reading live exports (`python3 -m pip show PyYAML` checks availability; install using the distribution's `python3-yaml` package if needed).

| Mode | Behavior |
|---|---|
| `--validate` / `--validate-only` | Offline source validation |
| `--dry-run` (default) | Read-only comparison and import preview |
| `--provision-profiles` | Explicitly create missing restricted native Codex profiles; validate existing profiles |
| `--apply` | Create missing workflows and update supported fields on owned, inactive workflows |
| `--status` | Read-only reconciliation status |
| `--export` | Render desired portable definitions to `workflows/exports/`; `--export-dir` overrides the destination |

Startup uses `KANDEV_SYNC_MODE=apply` by default. Exit zero indicates successful reconciliation or export. Pending changes, collisions and failures return non-zero and startup continues. CLI apply is scoped to the loopback backend and exact Kandev version v0.110.0.

### Ownership and recovery

The filename stem is the stable workflow configuration identifier. Step names are stable local keys within a workflow. `status/workflow-runtime/mappings.json` records server, workspace, workflow ID and each step ID after a verified creation. The file and apply lock are local, ignored by Git and owner-only. Existing unmapped workflows are collisions even when the name and description match. Renamed or replaced workflows and changed step identities require operator review.

If an existing agent profile is renamed in Kandev, a verified local `status/workflow-runtime/profile-identities.json` record can retain the original profile identity. Each entry is keyed by the configured profile alias and contains its configured agent, original profile name and immutable profile ID. Establish the ID from verified prior metadata before using this mechanism. A conflicting name or missing ID fails closed. This local record is owner-only and ignored by Git, and does not change the role assignment or live profile.

Before changing a mapped workflow, the adapter exports the actual definition and captures IDs and visible task associations under `status/backups/workflows/<timestamp>-<identifier>/`. Files are mode `0600`; directories are `0700`. Portable YAML is a configuration backup and cannot restore internal IDs or task history by reimporting.

The adapter applies prompt, color, agent profile ID, session policies, unclassified-fallback changes and verified safe entry/exit event updates with unchanged workflow/step identities. Structural, completion, transition or unrelated event differences are deferred. Prompt-only updates omit the event field. The v0.110.0 step update API has no description field. Step prompts are sourced from the role Markdown files. Workflows with active or resumable sessions, inaccessible task inventory or potentially hidden automation/project tasks are deferred. The adapter rechecks tasks and the observed step before each update and verifies the IDs, task associations and export afterward. The UI step endpoint lacks a cross-request transaction or compare-and-swap fence, so avoid concurrent operator edits or task launches during an apply.

If import fails, a durable creation intent prevents blind retry. Surviving IDs and observed definitions are recorded when available. Run `--status` to see the affected workflow, inspect the mapping and Kandev UI, then run `--apply --recover` only to recognize a complete verified creation. If an incomplete workflow remains, repair its existing steps manually; recovery will adopt it only if its recorded identity and full definition match. If backend rollback left no entity, inspect the intent and live workspace before clearing that specific mapping entry for an explicitly reviewed retry. A partial in-place update retains its pre-update backup and a subsequent apply rechecks live IDs and task state before considering remaining changes. No workflow or step deletion is performed by the adapter.

### Manual intervention for deferred changes

In Kandev, open Settings → Workspaces → Default Workspace → Workflows. Export the existing workflow for backup and edit the existing steps in place. Preserve IDs and task history. New or reordered steps, changed transitions, completion behavior and step deletion require a separately reviewed migration. Resolve ambiguous ownership and partial imports before applying again. The prompts are embedded in workflow steps. Saved prompts have their own portable `kandev_prompts` format if independent prompts are desired. No native remote sync is required. Quickfix remains deferred while the existing session is resumable. After the operator independently resolves that session, run `--dry-run`, `--apply`, and `--status` to reconcile safely.

Each desired workflow is an attended board with automatic work on configured step entry and manual transitions. Backlog, Plan Approval, Approval and Done have no assigned agent. Review steps request fresh profile sessions; the operator routes failed reviews to Implementation or Rework and repeats testing/review before Pull Request. A successful review can bypass Feature Development's Rework step by a manual move to Pull Request. Approval is an operator gate; v0.110.0 Kanban does not enforce a verdict-based conditional routing rule in these definitions. Pull Request auto-start requires human manual entry and a satisfactory review in the publication prompt before Git writes. The native event schema lacks a manual-entry-only launch predicate; the prompt verifies entry evidence and fails closed if unavailable. No auto-merge or deployment events are configured.

Kandev supports a backend startup config file separately. It is not a workflow import mechanism. See the [version-matched workflow format](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/workflow-import-export.md).

See [workflow automation and inactive creation procedure](../status/phase-03.1-workflow-automation.md) and [agent permissions](../status/phase-03.1-agent-permissions.md). Generated exports describe desired configuration, including deferred Quickfix changes.
