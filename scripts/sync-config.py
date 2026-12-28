#!/usr/bin/env python3
"""Reconcile local workflow sources using the Kandev v0.110.0 API."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlparse
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1] / "config"
VERSION = "v0.110.0"
STATE_DIR = ROOT.parent / "status/workflow-runtime"
BACKUP_DIR = ROOT.parent / "status/backups/workflows"
HUMAN_STEPS = {"Backlog", "Plan Approval", "Approval", "Done"}
REVIEW_STEPS = {"Review", "Code Review", "Security Review"}
SAFE_FIELDS = {"prompt", "color", "agent_profile", "profile_session_start_policy", "profile_session_end_policy", "disable_unclassified_fallback", "events"}
RESTRICTED_MODES = {"read-only", "workspace-write"}
STEP_DEFAULTS = {"prompt": "", "events": {}, "is_start_step": False, "show_in_command_panel": False,
                 "allow_manual_move": False, "auto_archive_after_hours": 0, "auto_advance_requires_signal": False,
                 "cancel_triggers_turn_complete": False, "complete_task_on_enter": False,
                 "disable_unclassified_fallback": False, "wip_limit": 0,
                 "profile_session_start_policy": "reuse", "profile_session_end_policy": "park", "stage_type": "custom"}


def validate_events(events):
    """Only the v0.110.0 entry/exit actions that cannot advance a task."""
    events = events or {}
    if not isinstance(events, dict) or set(events) - {"on_enter", "on_exit"}:
        raise ValueError("Unmanaged event trigger or automatic transition")
    for trigger, actions in events.items():
        if not isinstance(actions, list):
            raise ValueError("Events must be ordered action lists")
        seen = set()
        for action in actions:
            kind = action.get("type")
            allowed = {"auto_start_agent", "enable_plan_mode", "reset_agent_context", "set_session_mode"} if trigger == "on_enter" else {"disable_plan_mode"}
            if kind not in allowed or kind in seen or set(action) - {"type", "config"}:
                raise ValueError("Unsupported or duplicate event action")
            seen.add(kind)
            config = action.get("config", {})
            if kind == "set_session_mode":
                if not isinstance(config, dict) or set(config) != {"mode"} or config["mode"] not in RESTRICTED_MODES:
                    raise ValueError("Unsupported session permission mode")
            elif config not in ({}, None):
                raise ValueError("Unexpected action configuration")
        if "auto_start_agent" in seen and actions[-1]["type"] != "auto_start_agent":
            raise ValueError("Auto-start must be the final entry action")
    if any(a["type"] == "enable_plan_mode" for a in events.get("on_enter", [])) and not any(a["type"] == "disable_plan_mode" for a in events.get("on_exit", [])):
        raise ValueError("Planning steps require explicit plan-mode cleanup on exit")


def load_sources():
    import yaml
    assignments = json.loads((ROOT / "agents/assignments.json").read_text())
    executor = json.loads((ROOT / "executors/worktree.json").read_text())
    local_executor = ROOT / "executors/worktree.local.json"
    if local_executor.is_file():
        override = json.loads(local_executor.read_text())
        if set(override) != {"repository_url"}:
            raise ValueError("Local executor override may specify only repository_url")
        executor.update(override)
    target = executor.get("repository_url", "")
    if target:
        parsed_target = urlparse(target)
        if parsed_target.scheme != "https" or parsed_target.hostname != "github.com" or parsed_target.username or parsed_target.password or parsed_target.query or parsed_target.fragment or not parsed_target.path:
            raise ValueError("Repository locator must be a credential-free GitHub HTTPS URL")
    documents = []
    names = set()
    for path in sorted((ROOT / "workflows").glob("*.yaml")):
        document = yaml.safe_load(path.read_text())
        if set(document) != {"version", "type", "workflows"} or document["version"] != 2 or document["type"] != "kandev_workflow" or len(document["workflows"]) != 1:
            raise ValueError(f"Invalid portable envelope: {path.name}")
        workflow = document["workflows"][0]
        steps = workflow["steps"]
        if set(workflow) != {"name", "description", "steps"} or workflow["name"] in names or not steps or workflow["description"] != f"Managed by agentOrcestrator: {path.stem}":
            raise ValueError(f"Duplicate name or invalid ownership marker: {path.name}")
        names.add(workflow["name"])
        if [step["position"] for step in steps] != list(range(len(steps))) or len({step["name"] for step in steps}) != len(steps):
            raise ValueError(f"Invalid step ordering: {path.name}")
        if sum(bool(step.get("is_start_step")) for step in steps) != 1 or not steps[0].get("is_start_step") or steps[0]["name"] != "Backlog" or steps[-1]["name"] != "Done":
            raise ValueError(f"Expected a single first start step: {path.name}")
        for step in steps:
            if set(step) - (set(STEP_DEFAULTS) | {"name", "position", "color"}):
                raise ValueError(f"Unsupported authored step field: {path.name}")
            if type(step["position"]) is not int or not isinstance(step["name"], str) or not step["name"]:
                raise ValueError(f"Invalid step identity: {path.name}")
            for field in ("is_start_step", "show_in_command_panel", "allow_manual_move", "disable_unclassified_fallback", "complete_task_on_enter", "auto_advance_requires_signal", "cancel_triggers_turn_complete"):
                if field in step and type(step[field]) is not bool:
                    raise ValueError(f"Non-boolean workflow field: {field}")
            if not isinstance(step.get("color"), str) or not step["color"].startswith("bg-"):
                raise ValueError(f"Invalid color in {path.name}")
            validate_events(step.get("events"))
            if step.get("complete_task_on_enter", False) != (step["name"] == "Done"):
                raise ValueError(f"Completion is allowed only at Done: {path.name}")
            step.setdefault("complete_task_on_enter", False)
            step.setdefault("disable_unclassified_fallback", False)
            step.setdefault("is_start_step", False)
            step.setdefault("show_in_command_panel", False)
            step.setdefault("profile_session_end_policy", "park")
            if step["profile_session_end_policy"] not in {"complete", "park"}:
                raise ValueError("Invalid session end policy")
            role = step["name"]
            if role in HUMAN_STEPS:
                if step.get("agent_profile") or step.get("show_in_command_panel") or any((step.get("events") or {}).values()):
                    raise ValueError(f"Human-only step contains an agent assignment: {role}")
                step["stage_type"] = "approval" if role.endswith("Approval") else "hold" if role == "Backlog" else "custom"
                continue
            profile = assignments["profiles"][assignments["roles"][role]]
            if not profile["agent"] or not profile["profile"]:
                raise ValueError(f"Invalid profile assignment: {role}")
            for action in (step.get("events") or {}).get("on_enter", []):
                if action["type"] == "auto_start_agent" and profile.get("mode") not in RESTRICTED_MODES:
                    raise ValueError(f"Automated step requires a restricted profile: {role}")
                if action["type"] == "set_session_mode" and action["config"]["mode"] != profile.get("mode"):
                    raise ValueError(f"Step mode conflicts with the assigned restricted profile: {role}")
            step["prompt"] = "{{task_prompt}}\n\n" + (ROOT / "prompts" / f"{role}.md").read_text().strip()
            step.setdefault("profile_session_start_policy", "new" if role in REVIEW_STEPS else "reuse")
            if step["profile_session_start_policy"] not in {"new", "reuse"} or (role in REVIEW_STEPS and step["profile_session_start_policy"] != "new"):
                raise ValueError(f"Invalid session start policy for {role}")
            if step["profile_session_end_policy"] not in {"complete", "park"}:
                raise ValueError(f"Invalid session end policy for {role}")
            step["stage_type"] = "review" if role in REVIEW_STEPS else "work"
        documents.append((path.name, document))
    if names != {"Quickfix", "Feature Development", "DevOps"}:
        raise ValueError("Expected the three managed workflows")
    if executor["executor_type"] != "worktree" or executor["git_credentials_mode"] != "managed":
        raise ValueError("Expected managed Git credentials and a Worktree executor")
    return documents, assignments, executor


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Kandev:
    def __init__(self, url):
        parsed = urlparse(url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.username or parsed.password or parsed.path not in {"", "/"}:
            raise ValueError("Configuration adapter requires a local HTTP endpoint")
        self.url = url.rstrip("/")
        self.opener = build_opener(NoRedirect())

    def get(self, path, body=None, raw=False):
        # The only POST is the documented non-mutating import preview.
        if body is not None and not path.endswith("/workflows/import/preview"):
            raise ValueError("Only workflow import preview accepts a request body")
        return self.request(path, "POST" if body is not None else "GET", body, raw, "application/x-yaml")

    def write(self, path, method, data):
        if not ((method == "POST" and path.endswith("/workflows/import")) or
                (method == "POST" and path.startswith("/api/v1/agents/") and path.endswith("/profiles")) or
                (method == "PUT" and path.startswith("/api/v1/workflow/steps/"))):
            raise ValueError("Unsupported workflow mutation")
        headers = {}
        if method == "POST" and path.startswith("/api/v1/agents/") and path.endswith("/profiles"):
            # Use the same per-boot accidental-mutation interlock as the SPA.
            # The upstream API exposes it in the settings boot payload.
            token = self.get("/api/v1/app-state?path=%2Fsettings%2Fagents").get("interimSettingsInterlockToken")
            if not isinstance(token, str) or not token:
                raise ValueError("Settings interlock unavailable; profile creation deferred")
            headers["X-Kandev-Interim-Settings-Interlock"] = token
        return self.request(path, method, json.dumps(data).encode(), False, "application/json", headers)

    def request(self, path, method, body, raw, content_type, headers=None):
        request_headers = {"Content-Type": content_type} if body is not None else {}
        request_headers.update(headers or {})
        request = Request(self.url + path, data=body, method=method, headers=request_headers)
        try:
            with self.opener.open(request, timeout=20) as response:
                return response.read() if raw else json.load(response)
        except HTTPError as exc:
            print(f"[WARN] Kandev {path} returned HTTP {exc.code}", file=sys.stderr)
            raise


def check_restricted_profile(selection, profile):
    if selection.get("mode") is not None:
        if (selection["mode"] not in RESTRICTED_MODES or profile.get("mode") != selection["mode"]
                or profile.get("auto_approve") is not False or profile.get("cli_passthrough")
                or profile.get("command_prefix") or profile.get("env_vars") or profile.get("auto_fallback")
                or any(flag.get("enabled") for flag in (profile.get("cli_flags") or []))
                or profile.get("provider_kind") not in (None, "", "native")):
            raise ValueError("Restricted profile settings differ; operator review required")


def bind_profiles(documents, assignments, agents, identities=None):
    identities = identities or {}
    profiles = {}
    profiles_by_id = {}
    for agent in agents:
        for profile in agent.get("profiles", []):
            if profile.get("enabled"):
                key = (agent["name"], profile["name"])
                if key in profiles:
                    raise ValueError("Ambiguous enabled agent profile")
                profiles[key] = profile
                if profile.get("id"):
                    profiles_by_id[profile["id"]] = (agent["name"], profile)
    bindings = {}
    for _, document in documents:
        for step in document["workflows"][0]["steps"]:
            if step["name"] in HUMAN_STEPS:
                continue
            alias = assignments["roles"][step["name"]]
            selection = assignments["profiles"][alias]
            profile = profiles.get((selection["agent"], selection["profile"]))
            # A local, explicitly verified immutable ID preserves an existing
            # assignment when its display name is changed in Kandev. Never
            # select another profile merely because its name is similar.
            if alias in identities:
                identity = identities[alias]
                if identity["agent"] != selection["agent"] or identity["profile"] != selection["profile"]:
                    raise ValueError("Local profile identity does not match the configured assignment")
                resolved = profiles_by_id.get(identity["id"])
                if not resolved or resolved[0] != selection["agent"] or (profile and profile["id"] != identity["id"]):
                    raise ValueError("Verified local profile identity is unavailable or conflicts with the configured name")
                profile = resolved[1]
            if profile is None or not profile.get("id"):
                raise ValueError(f"Enabled profile unavailable: {selection['profile']}")
            check_restricted_profile(selection, profile)
            if any(a["type"] == "auto_start_agent" for a in (step.get("events") or {}).get("on_enter", [])) and selection.get("mode") not in RESTRICTED_MODES:
                raise ValueError("Automated step has no verified restricted profile")
            step["agent_profile"] = {key: value for key, value in {
                "agent_name": profile["agent_display_name"],
                "profile_name": profile["name"],
                "model": profile.get("model"),
                "mode": profile.get("mode"),
            }.items() if value is not None}
            bindings[(document["workflows"][0]["name"], step["name"])] = profile.get("id")
    return bindings


def provision_profiles(api, assignments, identities):
    """Explicit, idempotent native-profile creation; never update existing rows."""
    if api.get("/ready").get("version") != VERSION:
        raise ValueError("Unsupported profile API version")
    agents = api.get("/api/v1/agents")["agents"]
    by_agent = {a["name"]: a for a in agents}
    created = 0
    for alias, selection in assignments["profiles"].items():
        if "provision_from" not in selection:
            continue
        agent = by_agent[selection["agent"]]
        if agent["name"] != "codex-acp" or selection.get("mode") not in RESTRICTED_MODES:
            raise ValueError("Only verified restricted Codex ACP profiles can be provisioned")
        mode_info = api.get("/api/v1/agent-models/codex-acp")
        if mode_info.get("status") != "ok" or selection["mode"] not in {m["id"] for m in mode_info.get("modes", [])}:
            raise ValueError("Requested mode is not advertised by the installed ACP runtime")
        source = assignments["profiles"][selection["provision_from"]]
        identity = identities.get(selection["provision_from"], {})
        if identity and (identity["agent"] != source["agent"] or identity["profile"] != source["profile"]):
            raise ValueError("Base identity conflicts with the configured profile")
        base_profiles = [p for p in agent.get("profiles", []) if p.get("enabled") and (p["id"] == identity.get("id") if identity else p["name"] == source["profile"])]
        if len(base_profiles) != 1 or source["agent"] != agent["name"] or base_profiles[0].get("provider_kind") not in (None, "", "native") or not base_profiles[0].get("model"):
            raise ValueError("Native authenticated base profile unavailable")
        matches = [p for p in agent.get("profiles", []) if p["name"] == selection["profile"]]
        if len(matches) > 1:
            raise ValueError("Ambiguous profile name")
        if not matches:
            payload = {"name": selection["profile"], "model": base_profiles[0]["model"], "mode": selection["mode"],
                       "auto_approve": False, "cli_passthrough": False, "auto_fallback": False,
                       "cli_flags": [], "env_vars": []}
            api.write(f"/api/v1/agents/{agent['id']}/profiles", "POST", payload)
            created += 1
            # Re-read by name. A retry never blindly creates a duplicate.
            agent = next(a for a in api.get("/api/v1/agents")["agents"] if a["id"] == agent["id"])
            by_agent[agent["name"]] = agent
            matches = [p for p in agent.get("profiles", []) if p["name"] == selection["profile"]]
        if len(matches) != 1 or not matches[0].get("enabled") or matches[0].get("model") != base_profiles[0]["model"]:
            raise ValueError("Provisioned profile identity or model could not be verified")
        check_restricted_profile(selection, matches[0])
        print(f"[OK] {selection['profile']}: {selection['mode']}, automatic approval disabled")
    print(f"Profiles created: {created}")
    return 0


def canonical(workflow):
    result = {"prompt": "", **workflow}
    result["steps"] = []
    for step in workflow["steps"]:
        value = {**STEP_DEFAULTS, **step}
        value["events"] = {key: items for key, items in (value["events"] or {}).items() if items}
        for key in ("agent_profile", "session_target", "pull_from_step_position"):
            if value.get(key) is None:
                value.pop(key, None)
        if "agent_profile" in value:
            # Version 3 exports include model options, which are owned by the profile.
            value["agent_profile"] = {k: v for k, v in value["agent_profile"].items() if k != "config_options" and v != ""}
        result["steps"].append(value)
    return result


def matches(expected, actual):
    return canonical(expected) == canonical(actual)


def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(data)
    os.replace(temporary, path)
    path.chmod(0o600)


class State:
    def __init__(self, path, workspace, url):
        self.path = path
        self.data = json.loads(path.read_text()) if path.exists() else {"workspace": workspace, "url": url, "workflows": {}}
        if self.data["workspace"] != workspace or self.data["url"] != url:
            raise ValueError("Runtime mapping belongs to a different workspace or server")

    def save(self):
        private_write(self.path, (json.dumps(self.data, indent=2) + "\n").encode())

    @property
    def workflows(self):
        return self.data["workflows"]


@contextmanager
def apply_lock(state_dir, apply):
    if not apply:
        yield
        return
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_dir.chmod(0o700)
    fd = os.open(state_dir / "apply.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def live_workflow(api, workflow_id):
    import yaml
    raw = api.get(f"/api/v1/workflows/{workflow_id}/export", raw=True)
    workflows = yaml.safe_load(raw)["workflows"]
    if len(workflows) != 1:
        raise ValueError("Expected one exported workflow")
    steps = api.get(f"/api/v1/workflows/{workflow_id}/workflow/steps")["steps"]
    steps = sorted(steps, key=lambda step: step["position"])
    if len({s["name"] for s in steps}) != len(steps) or len({s["id"] for s in steps}) != len(steps):
        raise ValueError("Ambiguous remote step identities")
    if [(s["name"], s["position"]) for s in steps] != [(s["name"], s["position"]) for s in workflows[0]["steps"]]:
        raise ValueError("Step listing and export disagree")
    return workflows[0], steps, raw


def step_ids(steps):
    return {step["name"]: step["id"] for step in steps}


def verify_profiles(workflow, steps, bindings):
    return all((actual.get("agent_profile_id") or None) == bindings.get((workflow["name"], actual["name"])) for actual in steps)


def task_snapshot(api, base, workflow_id):
    import yaml
    # The task list deliberately hides automation and Agent Project tasks in
    # v0.110.0. Defer updates when those sources may conceal a live session.
    flags = api.get("/api/v1/features")
    projects, archived_projects = [], []
    if flags.get("agentProjects") is not False:
        projects = api.get(base + "/agent-projects")["projects"] or []
        archived_projects = api.get(base + "/agent-projects?archived=true")["projects"] or []
    automation = yaml.safe_load(api.get(base + "/automations/export", raw=True))
    hidden_sources = bool(projects or archived_projects or automation["automations"] or automation.get("warnings"))
    tasks = []
    page = 1
    while True:
        response = api.get(f"{base}/tasks?workflow_id={workflow_id}&include_archived=true&include_ephemeral=true&page_size=100&page={page}")
        batch = response["tasks"] or []
        tasks.extend(batch)
        if len(tasks) >= response["total"]:
            break
        if not batch:
            raise ValueError("Incomplete task inventory")
        page += 1
    if len({task["id"] for task in tasks}) != len(tasks):
        raise ValueError("Task inventory changed during pagination")
    active = hidden_sources
    for task in tasks:
        sessions = api.get(f"/api/v1/tasks/{task['id']}/sessions")["sessions"] or []
        if (task.get("session_count") is not None and task["session_count"] != len(sessions)) or (not sessions and task.get("state") in {"IN_PROGRESS", "RUNNING"}):
            active = True
        if any(session.get("state") not in {"COMPLETED", "FAILED", "CANCELLED"} for session in sessions):
            active = True
    return {task["id"]: task["workflow_step_id"] for task in tasks}, active


def backup(backup_dir, key, workflow_id, raw, steps, tasks):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    folder = backup_dir / f"{stamp}-{key}"
    # Protect the parent as well as each timestamped backup directory.
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup_dir.chmod(0o700)
    private_write(folder / "workflow.yaml", raw)
    private_write(folder / "identities.json", json.dumps({"workflow_id": workflow_id, "step_ids": step_ids(steps), "tasks": tasks}, indent=2).encode())
    return folder


def preview_import(api, base, document, bindings):
    payload = json.dumps(document, indent=2)
    result = api.get(base + "/workflows/import/preview", payload.encode())
    workflow = document["workflows"][0]
    if result.get("skipped"):
        raise ValueError("Name collision during preview")
    expected = {step["position"]: step for step in workflow["steps"] if "agent_profile" in step}
    selected = []
    for preview in result.get("steps", []):
        desired = expected.pop(preview["step_position"], None)
        match = preview.get("matched_profile") or {}
        if not desired or not match.get("id") or match["id"] != bindings[(workflow["name"], desired["name"])] or not match.get("updated_at"):
            raise ValueError("Exact agent profile binding unavailable")
        selected.append({"workflow_index": 0, "step_position": desired["position"],
                         "requested_profile": preview["requested_profile"], "profile_id": match["id"],
                         "profile_updated_at": match["updated_at"]})
    if expected:
        raise ValueError("Preview omitted required profile bindings")
    return {"yaml": payload, "step_profile_bindings": selected}


def identify_created(api, base, workflow, entry, state):
    rows = api.get(base + "/workflows")["workflows"]
    candidates = [row for row in rows if row["name"] == workflow["name"]]
    if len(candidates) != 1 or candidates[0].get("description") != workflow["description"]:
        return None
    workflow_id = candidates[0]["id"]
    if workflow_id in entry.get("prior_ids", []) or (entry.get("workflow_id") and entry["workflow_id"] != workflow_id):
        return None
    entry["workflow_id"] = workflow_id
    state.save()  # Record the observed identity even if the export read subsequently fails.
    actual, steps, _ = live_workflow(api, workflow_id)
    observed_ids = step_ids(steps)
    if any(observed_ids.get(name) != step_id for name, step_id in entry.get("step_ids", {}).items()):
        entry.update(observed_step_ids=observed_ids, observed_definition=actual)
        state.save()
        return None
    entry.update(workflow_id=workflow_id, step_ids=observed_ids, observed_steps=[s["name"] for s in steps], observed_definition=actual)
    state.save()
    return actual, steps


def create_managed(api, base, key, workflow, request, state, existing):
    entry = {"state": "creating", "name": workflow["name"], "prior_ids": [row["id"] for row in existing]}
    state.workflows[key] = entry
    state.save()  # Durable intent precedes the only create request.
    try:
        result = api.write(base + "/workflows/import", "POST", request)
        if workflow["name"] not in (result.get("created") or []):
            # A concurrent importer won the name. Never adopt its workflow.
            entry["state"] = "collision"
            state.save()
            return None
    except Exception:
        entry["state"] = "partial-create"
        state.save()
        try:
            identify_created(api, base, workflow, entry, state)
        except Exception:
            pass  # The durable intent prevents a blind retry when the API is unavailable.
        raise
    entry["state"] = "partial-create"
    state.save()
    return identify_created(api, base, workflow, entry, state)


def safe_changes(desired, actual, steps, bindings):
    want, have = canonical(desired), canonical(actual)
    if {k: v for k, v in want.items() if k != "steps"} != {k: v for k, v in have.items() if k != "steps"}:
        return None
    if [s["name"] for s in want["steps"]] != [s["name"] for s in have["steps"]]:
        return None
    if [s["name"] for s in steps] != [s["name"] for s in want["steps"]]:
        return None
    changes = []
    for target, old, live in zip(want["steps"], have["steps"], steps):
        changed = {key for key in target.keys() | old.keys() if target.get(key) != old.get(key)}
        if changed - SAFE_FIELDS:
            return None
        if "events" in changed:
            try:
                validate_events(target["events"])
                validate_events(old["events"])
            except (ValueError, TypeError, AttributeError):
                # The API replaces the whole events object. Do not remove
                # unrelated triggers/actions from a manually edited workflow.
                return None
            # Context resets and session-mode changes may be operator-owned.
            # Preserve them unless the desired definition explicitly retains them.
            for trigger, actions in old["events"].items():
                if any(action["type"] in {"reset_agent_context", "set_session_mode"}
                       and action not in target["events"].get(trigger, []) for action in actions):
                    return None
        patch = {key: target[key] for key in changed - {"agent_profile"}}
        profile_id = bindings.get((desired["name"], target["name"])) or ""
        if (live.get("agent_profile_id") or "") != profile_id or "agent_profile" in changed:
            patch["agent_profile_id"] = profile_id
        if patch:
            changes.append((live["id"], patch))
    return changes


def reconcile(api, documents, assignments, executor, export_dir=None, mode="dry-run",
              state_dir=STATE_DIR, backup_dir=BACKUP_DIR, recover=False):
    if api.get("/ready").get("version") != VERSION:
        raise ValueError(f"Adapter verified for {VERSION} only")
    workspaces = api.get("/api/v1/workspaces")["workspaces"]
    selected = [item for item in workspaces if item["name"] == executor["workspace"]]
    if len(selected) != 1:
        raise ValueError("Configured workspace missing or ambiguous")
    workspace = selected[0]["id"]
    base = f"/api/v1/workspaces/{workspace}"
    registered = api.get("/api/v1/executors")["executors"]
    print("[OK] Worktree executor available" if any(x["type"] == "worktree" for x in registered) else "[WARN] Worktree executor missing")
    repositories = api.get(base + "/repositories")["repositories"]
    target = executor.get("repository_url", "")
    if target:
        print("[OK] Development repository registered" if any(r.get("remote_url") == target for r in repositories) else "[WARN] Development repository not registered")
    else:
        print("[WARN] Development repository locator not configured locally")
    # Integration metadata is optional; the local config never depends on GitHub.
    try:
        query = urlencode({"workspace_id": workspace})
        github = api.get("/api/v1/github/status?" + query)
        settings = api.get("/api/v1/github/workspace-settings?" + query)
        connected = github.get("authenticated") and (github.get("automation") or {}).get("status") == "active"
        print("[OK] GitHub workspace integration connected" if connected else "[WARN] GitHub workspace integration unavailable")
        print("[OK] Managed workspace Git credentials selected" if settings.get("task_git_credentials_mode") == "managed" else "[WARN] Managed workspace Git credentials not selected")
    except Exception:
        print("[WARN] GitHub integration status unavailable; continuing with local configuration")
    identity_path = state_dir / "profile-identities.json"
    identities = json.loads(identity_path.read_text()) if identity_path.is_file() else {}
    bindings = bind_profiles(documents, assignments, api.get("/api/v1/agents")["agents"], identities)
    if export_dir:
        export_dir.mkdir(parents=True, exist_ok=True)
        for filename, document in documents:
            (export_dir / filename).write_text(json.dumps(document, indent=2) + "\n")
        print(f"[OK] Portable exports written to {export_dir}")
    if mode == "export":
        return 0
    pending = False
    with apply_lock(state_dir, mode == "apply"):
        state = State(state_dir / "mappings.json", workspace, api.url)
        existing = api.get(base + "/workflows")["workflows"]
        # Validate all missing imports before making any changes to the workspace.
        previews = {}
        for filename, document in documents:
            key = Path(filename).stem
            workflow = document["workflows"][0]
            if key not in state.workflows and not any(row["name"] == workflow["name"] for row in existing):
                try:
                    previews[key] = preview_import(api, base, document, bindings)
                except Exception as exc:
                    print(f"FAILED {workflow['name']}: preview rejected ({type(exc).__name__})")
                    pending = True
        if pending and mode == "apply":
            return 1  # Do not apply a partially validated configuration set.
        for filename, document in documents:
            key = Path(filename).stem
            workflow = document["workflows"][0]
            name = workflow["name"]
            try:
                outcome = reconcile_one(api, base, key, workflow, bindings, existing, state, previews.get(key), mode, backup_dir, recover)
                print(f"{outcome[0]} {name}: {outcome[1]}")
                pending |= outcome[0] in {"FAILED", "DEFERRED", "COLLISION"}
            except Exception as exc:
                print(f"FAILED {name}: {type(exc).__name__}; inspect runtime mapping and backup before retry")
                pending = True
    return int(pending)


def reconcile_one(api, base, key, workflow, bindings, existing, state, preview, mode, backup_dir, recover):
    name = workflow["name"]
    entry = state.workflows.get(key)
    same = [row for row in existing if row["name"] == name]
    if entry is None:
        if same:
            return "COLLISION", "unmapped workflow with the same name preserved"
        if not preview:
            return "FAILED", "no successful import preview"
        if mode != "apply":
            return "DEFERRED", "validated missing workflow; apply would create"
        result = create_managed(api, base, key, workflow, preview, state, existing)
        if result is None:
            return "COLLISION", "create did not establish ownership; no retry"
        actual, steps = result
        if not matches(workflow, actual) or not verify_profiles(workflow, steps, bindings):
            return "FAILED", "created workflow differs; actual IDs recorded, no automatic retry"
        state.workflows[key]["state"] = "ready"
        state.workflows[key].pop("observed_definition", None)
        state.save()
        return "CREATED", f"verified {len(steps)} steps and profile bindings"
    if entry["state"] == "collision":
        return "COLLISION", "previous concurrent create skipped; review mapping manually"
    if entry["state"] in {"creating", "partial-create"}:
        if mode != "apply" or not recover:
            return "DEFERRED", "incomplete creation intent; inspect recorded IDs, then use --apply --recover"
        result = identify_created(api, base, workflow, entry, state)
        if result is None:
            # A failed request with no observed entity may have been rolled back.
            # An explicit recovery may retry only after a fresh name check and preview.
            if same or entry.get("workflow_id"):
                return "DEFERRED", "partial creation ownership ambiguous; no mutation"
            return "DEFERRED", "no surviving workflow; review creation intent before clearing it manually"
        actual, steps = result
        if not matches(workflow, actual) or not verify_profiles(workflow, steps, bindings):
            return "DEFERRED", "incomplete workflow requires manual repair; IDs recorded"
        entry["state"] = "ready"
        entry.pop("observed_definition", None)
        state.save()
        return "UNCHANGED", "recovered verified complete workflow from recorded creation intent"
    if len(same) != 1 or same[0]["id"] != entry.get("workflow_id") or same[0].get("description") != workflow["description"] or same[0].get("source", "manual") != "manual":
        return "COLLISION", "mapped workflow missing or identity changed; no recreation"
    workflow_id = entry["workflow_id"]
    actual, steps, raw = live_workflow(api, workflow_id)
    if step_ids(steps) != entry["step_ids"] or actual.get("description") != workflow["description"]:
        return "DEFERRED", "step identity or ownership changed"
    changes = safe_changes(workflow, actual, steps, bindings)
    if changes is None:
        return "DEFERRED", "structural, transition, completion or unsupported field change"
    if not changes:
        if mode == "apply" and entry["state"] == "partial-update":
            entry["state"] = "ready"
            state.save()
        return "UNCHANGED", f"verified {len(steps)} steps and mapped IDs"
    if mode != "apply":
        return "DEFERRED", f"apply would update {len(changes)} steps in place"
    tasks, active = task_snapshot(api, base, workflow_id)
    if active:
        return "DEFERRED", "live or resumable task sessions present"
    folder = backup(backup_dir, key, workflow_id, raw, steps, tasks)
    entry.update(state="partial-update", backup=str(folder))
    state.save()
    for step_id, patch in changes:
        # Recheck the live step and task state before every independent mutation.
        current_tasks, active = task_snapshot(api, base, workflow_id)
        if current_tasks != tasks or active:
            return "DEFERRED", "task membership/session state changed during update; backup retained"
        current = api.get(f"/api/v1/workflow/steps/{step_id}")["step"]
        original = next(step for step in steps if step["id"] == step_id)
        if current != original:
            return "DEFERRED", "step changed during reconciliation; backup retained"
        response = api.write(f"/api/v1/workflow/steps/{step_id}", "PUT", patch)
        if response.get("id") != step_id:
            return "FAILED", "step update response did not preserve identity"
    updated, updated_steps, _ = live_workflow(api, workflow_id)
    after_tasks, active_after = task_snapshot(api, base, workflow_id)
    if not matches(workflow, updated) or not verify_profiles(workflow, updated_steps, bindings) or step_ids(updated_steps) != entry["step_ids"] or tasks != after_tasks or active_after:
        return "FAILED", "post-update verification failed; backup retained"
    entry["state"] = "ready"
    state.save()
    return "UPDATED", f"{len(changes)} steps updated; IDs and task associations verified"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--validate", "--validate-only", dest="mode", action="store_const", const="validate")
    for mode in ("dry-run", "apply", "export", "status", "provision-profiles"):
        modes.add_argument(f"--{mode}", dest="mode", action="store_const", const=mode)
    parser.set_defaults(mode="dry-run")
    parser.add_argument("--recover", action="store_true", help="Recover a complete, verified workflow after interrupted creation")
    parser.add_argument("--url", default="http://127.0.0.1:38429")
    parser.add_argument("--export-dir", type=Path, help="Write rendered portable YAML exports to this directory")
    args = parser.parse_args()
    try:
        documents, assignments, executor = load_sources()
        print("[OK] Local workflow definitions, prompts and assignments validated")
        if args.mode == "validate":
            return 0
        if args.mode == "provision-profiles":
            identity_path = STATE_DIR / "profile-identities.json"
            identities = json.loads(identity_path.read_text()) if identity_path.is_file() else {}
            with apply_lock(STATE_DIR, True):
                return provision_profiles(Kandev(args.url), assignments, identities)
        if args.recover and args.mode != "apply":
            parser.error("--recover requires --apply")
        export_dir = args.export_dir or (ROOT / "workflows/exports" if args.mode == "export" else None)
        return reconcile(Kandev(args.url), documents, assignments, executor, export_dir, args.mode, recover=args.recover)
    except Exception as exc:
        print(f"FAILED Configuration check unavailable: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
