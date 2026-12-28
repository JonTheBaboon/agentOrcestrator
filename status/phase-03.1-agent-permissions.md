# Phase 03.1 agent permissions

The installed Codex ACP model discovery API advertised `read-only` and `workspace-write` modes successfully. Five additional native Codex profiles were provisioned through the supported settings API, using the existing authenticated agent and model. The original authenticated profile and its immutable ID were preserved. The original profile's existing full-access mode was observed; it was neither changed nor selected for the new automated roles. Quickfix retains the previous assignments while its existing session is resumable.

| Profile | Mode | Intended roles |
|---|---|---|
| Codex-Analyst | read-only | Investigation, Specification, Analysis |
| Codex-Developer | workspace-write | Implementation, Rework |
| Codex-Tester | workspace-write | Testing, Validation |
| Codex-Reviewer | read-only | Review, Code Review, Security Review |
| Codex-Publisher | workspace-write | Pull Request |

All five were read back enabled with the native model, their specified mode and `auto_approve=false`, without credential duplication, environment overrides, command prefixes, fallback or enabled CLI flags. A second provisioning run created zero profiles. The initial HTTP 403 was the application settings interlock; the adapter now uses the same boot-payload header as the installed SPA, which upstream describes as an accidental-mutation/CSRF interlock. It does not persist or print the value.

The advertised ACP modes provide sandbox behavior: read-only requires approval for editing or network access; workspace-write permits work in the workspace with outside-workspace/network access subject to approval. These settings are technical controls supplied by Codex ACP. Running sandbox probes would execute an agent, so end-to-end enforcement remains untested. Automatic approval is disabled. User-granted approvals can expand capability. Specification's Kandev plan-mode event is an additional planning instruction and should not be treated as an independent filesystem sandbox.

Managed workspace Git credentials are shared through the configured workspace. Kandev does not expose a distinct per-step repository write permission in this workflow format. The Publisher profile provides workspace-write plus the reviewed publication prompt and approval requirements. Other roles forbid remote Git writes in their prompts. These role-specific Git restrictions are prompt-level controls, and network approvals must be reviewed by the operator. No unrestricted profile was provisioned and no push, PR, merge or deployment occurred.

Recovery: run `python3 scripts/sync-config.py --provision-profiles` to explicitly provision missing restricted profiles from the verified native base; existing profiles are checked and never overwritten. Ordinary startup does not create profiles. If a profile or mode changes, reconcile fails closed; inspect Settings → Agents and confirm mode and approvals before retrying. Do not assign the original unrestricted profile to automatic steps.
