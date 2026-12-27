# Phase 02.1 – GitHub integration verification

Date: 2026-12-27. Kandev v0.110.0, Default Workspace.

## Connection and repository

| Check | Result | Evidence |
|---|---|---|
| Dedicated workspace PAT | PASS | Kandev status reports authenticated, active PAT connection, account `JonTheBaboon`, host `github.com` |
| Repository discovery | PASS | Workspace provider search returned private `JonTheBaboon/northernExplorers` |
| Repository access | PASS | Provider inspection returned the verified owner, repository, credential-free HTTPS locator and default branch |
| Target remote | PASS | `https://github.com/JonTheBaboon/northernExplorers.git` matches local checkout and Kandev registration |
| Default branch metadata | PASS | `main` from GitHub and registered repository |
| Initial commit and actual `main` ref | BLOCKED | Provider branch listing returned zero branches. Local checkout also reports unborn `main` and no HEAD commit. |
| Managed workspace policy | PASS | `task_git_credentials_mode=managed`, scope `all` |
| Credential broker readiness | PASS | `GET /api/v1/git/credentials/resolve` returned HTTP 204 without a credential payload |
| Worktree executor | PASS | Existing Worktree executor and profile found; checkout capability probe returned `on_demand=true`, `sparse=true` |
| Workspace default | PASS | Previously unset; zero workspace tasks; set to existing `exec-worktree` and read back |
| Repository registration | PASS | Created one provider-backed repository and re-read it by ID; no host path |
| Branch listing after registration | PASS | Zero branches, consistent with the empty remote |
| Git HTTPS read capability | INDICATED | PAT connection capability `git_read=true`; authenticated provider API reads and broker readiness passed. Actual task-scoped Git transport was not executed. |
| Persistent clone, ownership and worktree materialization | BLOCKED | Registered `local_path` is empty and `managed_clone=false`. No initial commit or task launch. |
| Git/PR write permissions | UNVERIFIED | Capability metadata reports `git_write=true` and `pull_request_write=true`; no write operation was exercised. |

The operator's PAT was preserved. No raw PAT, secret lookup, credential lease redemption, token injection or remote repository mutation was performed. The target development checkout was only inspected using Git read commands.

## Version-matched configuration

Open **Settings → Workspaces → Default Workspace → Integrations → GitHub**. In the workspace automation connection card, select **Change connection**, then locate **Task Git access → Managed workspace credentials**. The current selection is already correct. The alternative is Inherit executor Git credentials. The connection form and `useTaskGitCredentials` hook show that the setting is distinct from the authentication method.

The supported version-specific API operations use the `/api/v1` prefix:

| Operation | Route |
|---|---|
| Read connection metadata | `GET /github/status?workspace_id=<id>` |
| Read task Git policy and scope | `GET /github/workspace-settings?workspace_id=<id>` |
| Set policy if needed | `PUT /github/workspace-settings` with `workspace_id` and `task_git_credentials_mode: "managed"` |
| Search accessible repositories | `GET /github/repos?workspace_id=<id>&q=northernExplorers&limit=20` |
| List GitHub branches | `GET /github/repos/JonTheBaboon/northernExplorers/branches?workspace_id=<id>` |
| Inspect canonical repository identity (read-only) | `POST /workspaces/<id>/repositories/remote-selection/inspect` with `remote_url` and `provider: "github"` |
| Register verified provider repository | `POST /workspaces/<id>/repositories/remote-selection` with returned descriptor |
| Registration inventory and details | `GET /workspaces/<id>/repositories`, `GET /repositories/<id>`, `GET /repositories/<id>/branches` |
| Worktree profile and options | `GET /executors`, `GET /executor-profiles`, `POST /workspaces/<id>/repository-checkout-capabilities` with repository ID and executor profile ID |
| Workspace default executor | `PATCH /workspaces/<id>` with `default_executor_id: "exec-worktree"`; confirm using GET |
| Credential broker readiness only | `GET /git/credentials/resolve` |

Kandev v0.110.0 uses agentctl as an on-demand Git credential helper in newly launched task processes with managed workspace credentials. The broker binds leases to task and repository scope. Its `gh` shim supports workspace-authenticated commands. The PAT stays inside Kandev. The existing managed policy required no change, and no executor credential override was configured. The supported registration path re-verifies the provider identity and deduplicates repository rows, but explicitly does not clone or create tasks. Clone materialization is part of eligible task/session execution. Source defines a workspace/provider-scoped clone path under the configured repo-clone base; no actual target directory or clone ownership exists to verify yet.

The remaining prerequisite is an operator-authorized initial commit in northernExplorers. Once it exists, the first authorized Worktree task can materialize and verify the persistent clone under `/data` and exercise authenticated HTTPS Git access. No development task or initialization commit was created in Phase 02.1.

## Source review

Matching upstream tag `v0.110.0`, commit `a7cdfb9b4da941f5ae7008bbde3943a733da85f0`, was inspected locally. Relevant source files:

- [GitHub routes and broker](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/github/controller.go)
- [Workspace policy hook](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/web/hooks/domains/github/use-task-git-credentials.ts) and [task access form](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/web/components/github/github-task-credentials-section.tsx)
- [Repository registration and deduplication](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/task/service/repository_selection_registration.go)
- [Repository API routes](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/task/handlers/repository_handlers.go)
- [Worktree and managed Git credentials documentation](https://github.com/kdlbs/kandev/blob/v0.110.0/docs/public/executors.md)
- [Provider-scoped clone implementation](https://github.com/kdlbs/kandev/blob/v0.110.0/apps/backend/internal/repoclone/clone.go)
