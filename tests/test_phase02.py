#!/usr/bin/env python3
"""Isolated Phase 02 regression checks; no production Git or Kandev writes."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sync_config", ROOT / "scripts/sync-config.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.docs, self.assignments, self.executor = SYNC.load_sources()
        self.api = FakeWorkflowAPI(self.executor)

    def reconcile(self, mode="apply", recover=False):
        return SYNC.reconcile(self.api, copy.deepcopy(self.docs), self.assignments, self.executor,
                              mode=mode, state_dir=self.path / "runtime", backup_dir=self.path / "backups", recover=recover)

    def test_create_idempotent_update_and_associations(self):
        self.assertEqual(self.reconcile("dry-run"), 1)
        self.assertFalse(self.api.writes)
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(len(self.api.writes), 3)
        ids = copy.deepcopy(self.api.identities())
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(len(self.api.writes), 3)
        quickfix_id = next(k for k, v in self.api.workflows.items() if v["name"] == "Quickfix")
        self.api.tasks = [{"id": "task-fixture", "workflow_id": quickfix_id, "workflow_step_id": self.api.steps[quickfix_id][1]["id"]}]
        self.api.session_state = "COMPLETED"
        quickfix = next(d[1]["workflows"][0] for d in self.docs if d[0] == "quickfix.yaml")
        quickfix["steps"][1]["prompt"] = "Updated investigation prompt"
        self.assignments["roles"]["Investigation"] = "reviewer"
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(self.api.identities(), ids)
        self.assertEqual(self.api.tasks[0]["workflow_step_id"], self.api.steps[quickfix_id][1]["id"])
        self.assertEqual(self.api.steps[quickfix_id][1]["agent_profile_id"], "reviewer-id")
        self.assertTrue(list((self.path / "backups").glob("*/workflow.yaml")))
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(len(self.api.writes), 4)
        quickfix["steps"][1]["prompt"] = "Another change"
        self.api.session_state = "RUNNING"
        self.assertEqual(self.reconcile(), 1)
        self.assertEqual(len(self.api.writes), 4)

    def test_unmanaged_collision_and_partial_create(self):
        self.api.workflows["manual"] = {"name": "Quickfix", "description": "Managed by agentOrcestrator: quickfix", "steps": []}
        self.api.steps["manual"] = []
        self.api.fail_import = "DevOps"
        self.assertEqual(self.reconcile(), 1)
        mapping = json.loads((self.path / "runtime/mappings.json").read_text())
        self.assertEqual(mapping["workflows"]["devops"]["state"], "partial-create")
        self.assertTrue(mapping["workflows"]["devops"]["step_ids"])
        writes = len(self.api.writes)
        self.assertEqual(self.reconcile(), 1)
        self.assertEqual(len(self.api.writes), writes)
        self.assertEqual(self.api.workflows["manual"]["steps"], [])
        self.assertEqual(self.reconcile(recover=True), 1)
        self.assertEqual(len(self.api.writes), writes)

    def test_invalid_yaml_and_structural_change(self):
        from unittest.mock import patch
        config = self.path / "config"
        shutil.copytree(ROOT / "config", config)
        (config / "workflows/quickfix.yaml").write_text("[")
        with patch.object(SYNC, "ROOT", config):
            with self.assertRaises(Exception):
                SYNC.load_sources()
        self.assertEqual(self.reconcile(), 0)
        self.docs[0][1]["workflows"][0]["steps"][0]["color"] = "bg-red-500"
        self.docs[0][1]["workflows"][0]["steps"][1]["position"] = 4
        self.assertEqual(self.reconcile(), 1)
        self.assertEqual(len(self.api.writes), 3)

    def test_private_repository_locator_is_local_only(self):
        from unittest.mock import patch
        config = self.path / "config"
        shutil.copytree(ROOT / "config", config, ignore=shutil.ignore_patterns("worktree.local.json"))
        override = config / "executors/worktree.local.json"
        with patch.object(SYNC, "ROOT", config):
            self.assertEqual(SYNC.load_sources()[2]["repository_url"], "")
            override.write_text(json.dumps({"repository_url": "https://github.com/example/private-repo.git"}))
            self.assertEqual(SYNC.load_sources()[2]["repository_url"], "https://github.com/example/private-repo.git")
            override.write_text(json.dumps({"repository_url": "https://user:placeholder@github.com/example/private-repo.git"}))
            with self.assertRaises(ValueError):
                SYNC.load_sources()

    def test_verified_profile_identity_survives_rename(self):
        self.assertEqual(self.reconcile(), 0)
        before = copy.deepcopy(self.api.identities())
        profile = next(p for p in self.api.agents[0]["profiles"] if p["id"] == "analyst-id")
        profile["name"] = "Renamed Codex"
        for workflow in self.api.workflows.values():
            for step in workflow["steps"]:
                if step.get("agent_profile", {}).get("profile_name") == "Codex-Analyst":
                    step["agent_profile"]["profile_name"] = profile["name"]
        pin = {"analyst": {"agent": "codex-acp", "profile": "Codex-Analyst", "id": "analyst-id"}}
        (self.path / "runtime/profile-identities.json").write_text(json.dumps(pin))
        self.assertEqual(self.reconcile("status"), 0)
        self.assertEqual(len(self.api.writes), 3)
        self.assertEqual(self.api.identities(), before)

    def test_partial_update_resumes_from_verified_identities(self):
        self.assertEqual(self.reconcile(), 0)
        baseline = copy.deepcopy(self.api.identities())
        workflow = self.docs[0][1]["workflows"][0]
        workflow["steps"][1]["prompt"] = "Updated analysis"
        workflow["steps"][3]["prompt"] = "Updated implementation"
        self.api.fail_update = self.api.steps["wf-0"][3]["id"]
        self.assertEqual(self.reconcile(), 1)
        mapping = json.loads((self.path / "runtime/mappings.json").read_text())
        self.assertEqual(mapping["workflows"]["devops"]["state"], "partial-update")
        self.assertEqual(self.api.identities(), baseline)
        self.api.fail_update = None
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(self.api.identities(), baseline)
        for path in (self.path / "backups").glob("*/workflow.yaml"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_event_updates_preserve_ids_and_unrelated_events(self):
        desired = copy.deepcopy(self.docs)
        for _, doc in self.docs:
            for step in doc["workflows"][0]["steps"]:
                step["events"] = {}
        self.assertEqual(self.reconcile(), 0)
        ids = copy.deepcopy(self.api.identities())
        self.api.tasks = [{"id": "fixture", "workflow_id": "wf-0", "workflow_step_id": self.api.steps["wf-0"][1]["id"]}]
        self.docs = desired
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(self.api.identities(), ids)
        before = len(self.api.writes)
        self.assertEqual(self.reconcile(), 0)
        self.assertEqual(len(self.api.writes), before)
        self.docs[0][1]["workflows"][0]["steps"][1]["prompt"] += "\nAdditional acceptance criteria."
        self.assertEqual(self.reconcile(), 0)
        self.assertNotIn("events", self.api.writes[-1][2])
        self.api.workflows["wf-0"]["steps"][1]["events"]["on_turn_complete"] = [{"type": "move_to_next"}]
        before = len(self.api.writes)
        self.assertEqual(self.reconcile(), 1)
        self.assertEqual(len(self.api.writes), before)
        self.assertIn("on_turn_complete", self.api.workflows["wf-0"]["steps"][1]["events"])
        events = self.api.workflows["wf-0"]["steps"][1]["events"]
        del events["on_turn_complete"]
        events["on_enter"].insert(0, {"type": "reset_agent_context"})
        self.assertEqual(self.reconcile(), 1)
        self.assertEqual(len(self.api.writes), before)
        self.assertEqual(events["on_enter"][0]["type"], "reset_agent_context")

    def test_source_derived_step_entry_and_creation_model(self):
        # Simulation of the v0.110.0 SelectAutoStartStep and ordered entry
        # event dispatch, not a live agent/runtime invocation.
        for _, doc in self.docs:
            steps = doc["workflows"][0]["steps"]
            starts = lambda s: sum(a["type"] == "auto_start_agent" for a in s["events"].get("on_enter", []))
            self.assertEqual(next(s for s in steps if s["is_start_step"])["name"], "Backlog")
            self.assertNotEqual(next(s for s in steps if starts(s))["name"], "Backlog")
            for step in steps:
                self.assertEqual(starts(step), 0 if step["name"] in SYNC.HUMAN_STEPS else 1)
                self.assertNotIn("on_turn_complete", step["events"])
                if step["name"] in SYNC.REVIEW_STEPS:
                    self.assertEqual(step["profile_session_start_policy"], "new")
                if step["name"] == "Specification":
                    self.assertEqual(step["events"]["on_enter"][0]["type"], "enable_plan_mode")
                    self.assertEqual(step["events"]["on_exit"], [{"type": "disable_plan_mode"}])
        for events in ({"on_turn_complete": [{"type": "move_to_next"}]}, {"on_enter": [{"type": "auto_start_agent"}, {"type": "auto_start_agent"}]}, {"on_enter": [{"type": "set_session_mode", "config": {"mode": "agent-full-access"}}]}):
            with self.assertRaises(ValueError):
                SYNC.validate_events(events)

    def test_restricted_profile_provisioning_is_idempotent(self):
        self.api.agents[0]["profiles"] = self.api.agents[0]["profiles"][:1]
        self.assertEqual(SYNC.provision_profiles(self.api, self.assignments, {}), 0)
        self.assertEqual(len(self.api.writes), 5)
        for _, _, payload in self.api.writes:
            self.assertIn(payload["mode"], SYNC.RESTRICTED_MODES)
            self.assertFalse(payload["auto_approve"])
            self.assertEqual(payload["env_vars"], [])
        self.assertEqual(SYNC.provision_profiles(self.api, self.assignments, {}), 0)
        self.assertEqual(len(self.api.writes), 5)


class FakeWorkflowAPI:
    url = "http://127.0.0.1:38429"

    def __init__(self, executor):
        self.executor = executor
        self.workflows = {}
        self.steps = {}
        self.writes = []
        self.tasks = []
        self.session_state = "COMPLETED"
        self.fail_import = None
        self.fail_update = None
        self.agents = [
            {"id": "codex-agent", "name": "codex-acp", "profiles": [{"id": "codex-id", "name": "codexMainModell", "agent_display_name": "Codex", "model": "model", "enabled": True}]},
            {"name": "claude-acp", "profiles": [{"id": "claude-id", "name": "ClaudeMainModell", "agent_display_name": "Claude", "model": "sonnet", "enabled": True}]},
        ]
        for alias, selection in json.loads((ROOT / "config/agents/assignments.json").read_text())["profiles"].items():
            if selection.get("mode"):
                self.agents[0]["profiles"].append({"id": alias + "-id", "name": selection["profile"], "agent_display_name": "Codex", "model": "model", "enabled": True, "mode": selection["mode"], "auto_approve": False})

    def identities(self):
        return {key: SYNC.step_ids(steps) for key, steps in self.steps.items()}

    def get(self, path, body=None, raw=False):
        if path == "/ready": return {"version": SYNC.VERSION}
        if path == "/api/v1/features": return {"agentProjects": False}
        if path == "/api/v1/workspaces": return {"workspaces": [{"name": self.executor["workspace"], "id": "fixture"}]}
        if path == "/api/v1/executors": return {"executors": [{"type": "worktree"}]}
        if path == "/api/v1/agents": return copy.deepcopy({"agents": self.agents})
        if path == "/api/v1/agent-models/codex-acp": return {"status": "ok", "modes": [{"id": "read-only"}, {"id": "workspace-write"}]}
        if path.startswith("/api/v1/github/status?"): return {"authenticated": False}
        if path.startswith("/api/v1/github/workspace-settings?"): return {"task_git_credentials_mode": "managed"}
        if path.endswith("/repositories"): return {"repositories": []}
        if "/agent-projects" in path: return {"projects": []}
        if path.endswith("/automations/export"): return b'{"automations": []}'
        if path.endswith("/workflows/import/preview"):
            doc = json.loads(body)
            profile_ids = {p["name"]: p["id"] for a in self.agents for p in a["profiles"]}
            steps = [{"step_position": s["position"], "requested_profile": s["agent_profile"], "matched_profile": {"id": profile_ids[s["agent_profile"]["profile_name"]], "updated_at": "fixture"}} for s in doc["workflows"][0]["steps"] if "agent_profile" in s]
            return {"skipped": [], "steps": steps}
        if path.endswith("/workflows"):
            return {"workflows": [{"id": k, "name": v["name"], "description": v["description"]} for k, v in self.workflows.items()]}
        if path.endswith("/export"):
            return json.dumps({"workflows": [self.workflows[path.split("/")[-2]]]}).encode()
        if path.endswith("/workflow/steps"):
            return copy.deepcopy({"steps": self.steps[path.split("/")[-3]]})
        if path.startswith("/api/v1/workflow/steps/"):
            return {"step": copy.deepcopy(next(s for steps in self.steps.values() for s in steps if s["id"] == path.split("/")[-1]))}
        if "/tasks?workflow_id=" in path:
            tasks = [t for t in self.tasks if t["workflow_id"] == path.split("workflow_id=")[1].split("&")[0]]
            return {"tasks": copy.deepcopy(tasks), "total": len(tasks)}
        if path.endswith("/sessions"):
            return {"sessions": [{"state": self.session_state}]}
        raise AssertionError(path)

    def write(self, path, method, data):
        self.writes.append((path, method, copy.deepcopy(data)))
        if path.endswith("/profiles"):
            profile = {**data, "id": "new-" + data["name"], "enabled": True, "agent_display_name": "Codex"}
            self.agents[0]["profiles"].append(profile)
            return profile
        if method == "POST":
            workflow = json.loads(data["yaml"])["workflows"][0]
            key = "wf-" + str(len(self.workflows))
            self.workflows[key] = workflow
            profile_ids = {b["step_position"]: b["profile_id"] for b in data["step_profile_bindings"]}
            self.steps[key] = [{**s, "id": f"{key}-{s['position']}", "agent_profile_id": profile_ids.get(s["position"], "")} for s in workflow["steps"]]
            if workflow["name"] == self.fail_import:
                workflow["steps"] = workflow["steps"][:1]
                self.steps[key] = self.steps[key][:1]
                raise OSError("fixture partial write")
            return {"created": [workflow["name"]]}
        key, step = next((k, s) for k, steps in self.steps.items() for s in steps if s["id"] == path.split("/")[-1])
        if step["id"] == self.fail_update:
            raise OSError("fixture update failure")
        portable = self.workflows[key]["steps"][step["position"]]
        step.update(data)
        portable.update({k: v for k, v in data.items() if k != "agent_profile_id"})
        if "agent_profile_id" in data:
            p = next(p for a in self.agents for p in a["profiles"] if p["id"] == data["agent_profile_id"])
            portable["agent_profile"] = {"agent_name": p["agent_display_name"], "profile_name": p["name"], "model": p["model"], "mode": p.get("mode")}
        return copy.deepcopy(step)


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="phase02-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        shutil.copytree(ROOT / "scripts", self.root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "config", self.root / "config")
        (self.root / "status").mkdir()
        (self.root / "status/runtime").write_text("podman\n")
        self.bin = Path(self.temp.name) / "bin"
        self.bin.mkdir()
        self.env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
        self.git("init", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-m", "fixture")
        self.remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(self.remote)], check=True, capture_output=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "-u", "origin", "main")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True, capture_output=True, text=True).stdout

    def run_script(self, name, *args, **env):
        return subprocess.run(["bash", str(self.root / "scripts" / name), *args], cwd=self.root, env={**self.env, **env}, capture_output=True, text=True, timeout=30)

    def mock(self, name, source):
        path = self.bin / name
        path.write_text("#!/usr/bin/env bash\n" + source)
        path.chmod(0o755)

    def test_dirty_and_timeout(self):
        (self.root / "dirty").write_text("local edit")
        result = self.run_script("update-repository.sh")
        self.assertIn("local changes", result.stdout + result.stderr)
        self.assertEqual((self.root / "dirty").read_text(), "local edit")
        (self.root / "dirty").unlink()
        real_git = shutil.which("git")
        self.mock("git", f'if [[ " $* " == *" pull "* ]]; then sleep 10; else exec {real_git} "$@"; fi\n')
        start = time.monotonic()
        result = self.run_script("update-repository.sh", KANDEV_GIT_TIMEOUT="1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("timed out", result.stderr)
        self.assertLess(time.monotonic() - start, 8)

    def test_divergence(self):
        other = Path(self.temp.name) / "other"
        subprocess.run(["git", "clone", "-b", "main", str(self.remote), str(other)], check=True, capture_output=True, env=self.env)
        (other / "remote-change").write_text("remote")
        for args in (["add", "."], ["commit", "-m", "remote"], ["push"]):
            subprocess.run(["git", *args], cwd=other, env=self.env, check=True, capture_output=True)
        (self.root / "local-change").write_text("local")
        self.git("add", ".")
        self.git("commit", "-m", "local")
        before = self.git("rev-parse", "HEAD")
        result = self.run_script("update-repository.sh")
        self.assertEqual(result.returncode, 0)
        self.assertIn("diverged", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)

    def test_offline_startup_and_browser_flags(self):
        self.mock("podman", '''case "$*" in
  *'Host.Security.Rootless'*) echo true;;
  *'Config.Image'*) echo ghcr.io/kdlbs/kandev:latest;;
  *'Destination'*) echo kandev-data;;
  *'RestartPolicy'*) echo unless-stopped;;
  *'PortBindings'*) echo 127.0.0.1:38429;;
  *'State.Running'*) echo true;;
  *'State.Status'*) echo running;;
  *'claude auth status'*) exit 1;;
esac
''')
        self.mock("curl", "exit 0\n")
        real_git = shutil.which("git")
        self.mock("git", f'if [[ " $* " == *" pull "* ]]; then exit 1; else exec {real_git} "$@"; fi\n')
        marker = Path(self.temp.name) / "browser-launched"
        self.mock("firefox", f'printf "%s" "$1" > "{marker}"\n')
        result = self.run_script("start.sh", "--no-sync", DISPLAY=":fixture")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("codex authenticated", result.stdout)
        self.assertIn("claude authentication pending", result.stderr)
        self.assertIn("pull failed", result.stderr)
        for _ in range(20):
            if marker.exists(): break
            time.sleep(0.05)
        self.assertEqual(marker.read_text(), "http://127.0.0.1:38429")
        marker.unlink()
        result = self.run_script("start.sh", "--no-pull", "--no-browser", "--no-agent-check", "--no-sync", DISPLAY=":fixture")
        self.assertEqual(result.returncode, 0)
        self.assertFalse(marker.exists())
        self.mock("python3", "exit 1\n")
        result = self.run_script("start.sh", "--no-browser", "--no-agent-check")
        self.assertEqual(result.returncode, 0)
        self.assertIn("configuration reconciliation requires operator attention", result.stderr)


if __name__ == "__main__":
    unittest.main()
