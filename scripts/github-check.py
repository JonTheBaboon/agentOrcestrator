#!/usr/bin/env python3
"""Perform authenticated, read-only GitHub capability checks without exposing secrets."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
ALLOWED = {"GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT", "GITHUB_PERSONAL_ACCESS_TOKEN", "GITHUB_OWNER", "GITHUB_REPOSITORY"}


def dotenv() -> dict[str, str]:
    values: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", raw)
        if not match or match.group(1) not in ALLOWED:
            continue
        key, value = match.groups()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        values[key] = value
    return values


def setting(name: str, file_values: dict[str, str], default: str = "") -> str:
    return os.environ[name] if name in os.environ else file_values.get(name, default)


def origin_repo() -> tuple[str, str]:
    proc = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, text=True, capture_output=True, timeout=10)
    if proc.returncode:
        return "", ""
    url = proc.stdout.strip()
    match = re.search(r"github\.com[/:]([^/]+)/([^/]+?)(?:\.git)?$", url)
    return match.groups() if match else ("", "")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


def request(path: str, token: str) -> tuple[str, object | None, dict[str, str]]:
    url = API + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "kandev-phase-01-check", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=15) as response:
            return "VERIFIED", json.load(response), dict(response.headers)
    except urllib.error.HTTPError as exc:
        status = "DENIED" if exc.code in (401, 403) else "UNKNOWN"
        return status, None, dict(exc.headers)
    except (OSError, ValueError) as exc:
        return "UNKNOWN", {"error": type(exc).__name__}, {}


def main() -> int:
    if any(arg in {"-h", "--help"} for arg in sys.argv[1:]):
        print("Usage: python3 scripts/github-check.py")
        print("Perform GET-only GitHub REST and temporary read-only Git transport checks.")
        return 0
    if len(sys.argv) > 1:
        print(f"FAIL: Unknown argument: {sys.argv[1]}")
        return 2
    file_values = dotenv()
    token = setting("GITHUB_TOKEN", file_values)
    if not token:
        for alias in ("GH_TOKEN", "GITHUB_PAT", "GITHUB_PERSONAL_ACCESS_TOKEN"):
            token = setting(alias, file_values)
            if token:
                break
    derived_owner, derived_repo = origin_repo()
    owner = setting("GITHUB_OWNER", file_values, derived_owner)
    repo = setting("GITHUB_REPOSITORY", file_values, derived_repo)
    valid = re.compile(r"^[A-Za-z0-9_.-]+$")
    if not owner or not repo or not valid.fullmatch(owner) or not valid.fullmatch(repo):
        print("FAIL: A valid GitHub owner and repository are required.")
        return 2

    print(f"Repository: {owner}/{repo}")
    print(f"Credential source: {'configured PAT' if token else 'none (unauthenticated API)'}")
    capabilities: dict[str, tuple[str, str]] = {}
    auth_status, user, auth_headers = request("/user", token)
    if auth_status == "VERIFIED" and isinstance(user, dict):
        print(f"Authenticated user: {user.get('login', 'unknown')}")
        capabilities["Authentication"] = ("VERIFIED", "GET /user succeeded")
    else:
        print(f"Authentication: {auth_status}")
        capabilities["Authentication"] = (auth_status if token else "NOT TESTED", "No valid configured PAT" if not token else "GET /user rejected")
    if auth_headers:
        print(f"Rate limit: remaining={auth_headers.get('X-RateLimit-Remaining', 'unknown')} limit={auth_headers.get('X-RateLimit-Limit', 'unknown')}")

    metadata_status, metadata, _ = request(f"/repos/{owner}/{repo}", token)
    capabilities["Read repository metadata"] = (metadata_status, "GET repository metadata")
    default_branch = ""
    if metadata_status == "VERIFIED" and isinstance(metadata, dict):
        default_branch = str(metadata.get("default_branch") or "")
        permissions = metadata.get("permissions") or {}
        features = [name for name in ("issues", "projects", "wiki", "discussions") if metadata.get(f"has_{name}")]
        print(f"Metadata: visibility={metadata.get('visibility')} default_branch={default_branch or 'none'} archived={metadata.get('archived')}")
        print("Reported repository permissions: " + ", ".join(f"{key}={bool(value)}" for key, value in permissions.items()))
        print("Enabled features: " + (", ".join(features) or "none reported"))
        write_indicated = bool(permissions.get("push"))
        admin_indicated = bool(permissions.get("admin"))
    else:
        write_indicated = admin_indicated = False

    checks = {
        "Read repository contents": f"/repos/{owner}/{repo}/contents/",
        "List branches": f"/repos/{owner}/{repo}/branches?per_page=5",
        "Read commit history": f"/repos/{owner}/{repo}/commits?per_page=5",
        "Read pull requests": f"/repos/{owner}/{repo}/pulls?state=open&per_page=5",
        "Read issues": f"/repos/{owner}/{repo}/issues?state=open&per_page=5",
        "Read GitHub Actions workflows": f"/repos/{owner}/{repo}/actions/workflows?per_page=5",
    }
    for capability, path in checks.items():
        status, data, _ = request(path, token)
        note = "GET succeeded"
        if capability == "Read repository contents" and status == "VERIFIED" and isinstance(data, list):
            names = [str(item.get("name")) for item in data[:20] if isinstance(item, dict)]
            note += "; names=" + (", ".join(names) or "empty repository")
        capabilities[capability] = (status, note if status == "VERIFIED" else "Request unavailable or rejected")

    if default_branch:
        branch = urllib.parse.quote(default_branch, safe="")
        status, _, _ = request(f"/repos/{owner}/{repo}/branches/{branch}/protection", token)
        capabilities["Read branch protection information"] = (status, "GET branch protection")
    else:
        capabilities["Read branch protection information"] = ("UNKNOWN", "No default branch")

    remote = f"https://github.com/{owner}/{repo}.git"
    git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never"}
    askpass_path: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="kandev-github-check-") as temp_dir:
            if token:
                askpass_path = Path(temp_dir) / "askpass.sh"
                askpass_path.write_text('#!/bin/sh\ncase "$1" in *Username*) printf "%s\\n" "x-access-token";; *) printf "%s\\n" "$GITHUB_CHECK_TOKEN";; esac\n', encoding="utf-8")
                askpass_path.chmod(0o700)
                git_env.update({"GIT_ASKPASS": str(askpass_path), "GITHUB_CHECK_TOKEN": token})
            ls_remote = subprocess.run(["git", "ls-remote", remote], env=git_env, text=True, capture_output=True, timeout=30)
            capabilities["Clone repository"] = ("VERIFIED" if ls_remote.returncode == 0 else "DENIED", "git ls-remote with configured PAT" if token else "git ls-remote using existing credentials/public access")
            if ls_remote.returncode == 0:
                clone = subprocess.run(["git", "clone", "--bare", "--filter=blob:none", "--no-tags", remote, str(Path(temp_dir) / "repo.git")], env=git_env, text=True, capture_output=True, timeout=60)
                if clone.returncode != 0:
                    capabilities["Clone repository"] = ("UNKNOWN", "ls-remote succeeded but temporary bare clone failed")
    except (OSError, subprocess.TimeoutExpired):
        capabilities["Clone repository"] = ("UNKNOWN", "Git transport check failed safely")

    capabilities.update({
        "Create branches": ("INDICATED" if write_indicated else "UNKNOWN", "Repository push metadata only; no write attempted"),
        "Push commits": ("INDICATED" if write_indicated else "UNKNOWN", "Repository push metadata only; token and rules may restrict"),
        "Create pull requests": ("INDICATED" if write_indicated else "UNKNOWN", "No write attempted"),
        "Create issues": ("INDICATED" if write_indicated else "UNKNOWN", "No write attempted"),
        "Modify workflows": ("UNKNOWN", "Workflow scope not proven; no write attempted"),
        "Modify repository settings": ("INDICATED" if admin_indicated else "UNKNOWN", "Repository admin metadata only; no write attempted"),
    })
    print("\nCapability matrix")
    for name, (status, evidence) in capabilities.items():
        print(f"{name} | {status} | {evidence}")
    return 0 if all(value[0] == "VERIFIED" for key, value in capabilities.items() if key.startswith("Read ") or key in {"List branches", "Clone repository"}) else 1


if __name__ == "__main__":
    raise SystemExit(main())
