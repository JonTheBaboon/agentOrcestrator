#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"
if [[ ${1:-} == --help ]]; then
  echo 'Usage: ./scripts/update-repository.sh (non-interactive, fast-forward only)'
  exit 0
fi
[[ $# -eq 0 ]] || die 'Unexpected argument'
set_config KANDEV_GIT_TIMEOUT 15
[[ $KANDEV_GIT_TIMEOUT =~ ^[1-9][0-9]{0,3}$ ]] || die 'Invalid KANDEV_GIT_TIMEOUT'
skip() { log_warn "Repository update skipped: $*"; exit 0; }
command_exists git && command_exists timeout || skip 'git or timeout unavailable'
cd -- "$REPO_ROOT"
[[ $(git rev-parse --show-toplevel 2>/dev/null) == "$REPO_ROOT" ]] || skip 'not the infrastructure checkout'
[[ $(git branch --show-current) == main ]] || skip 'current branch is not main'
working_tree=$(git status --porcelain --untracked-files=normal 2>/dev/null) || skip 'working tree status unavailable'
[[ -z $working_tree ]] || skip 'working tree contains local changes'
upstream=$(git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' 2>/dev/null) || skip 'no upstream configured'
remote=$(git config --get branch.main.remote) || skip 'no upstream remote'
[[ $remote != . && $upstream == "$remote/main" ]] || skip 'upstream is not a remote main branch'
git remote get-url "$remote" >/dev/null 2>&1 || skip 'upstream remote is unavailable'
before=$(git rev-parse HEAD)
if ! GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=Never GIT_SSH_COMMAND='ssh -o BatchMode=yes' timeout --kill-after=3 "${KANDEV_GIT_TIMEOUT}s" git -c credential.interactive=false pull --ff-only >/dev/null 2>&1; then
  skip 'pull failed, timed out, or history diverged; using local checkout'
fi
after=$(git rev-parse HEAD)
if [[ $before != "$after" ]]; then
  log_info 'Infrastructure repository updated'
  exit 10
fi
log_info 'Infrastructure repository already current'
