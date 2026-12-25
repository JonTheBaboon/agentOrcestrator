#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then echo 'Usage: ./scripts/verify.sh'; echo 'Verify the Kandev installation; exits non-zero when a required check fails.'; exit 0; fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"
failures=0
result() { printf '%-5s %s\n' "$1" "$2"; [[ $1 != FAIL ]] || failures=$((failures + 1)); }
if load_config && validate_config; then result PASS 'Configuration parses and validates'; else result FAIL 'Configuration is invalid'; exit 1; fi
if detect_runtime; then result PASS "Runtime is functional: $RUNTIME"; else result FAIL 'No functional runtime'; exit 1; fi
if [[ $RUNTIME == podman ]]; then
  [[ $(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null) == true ]] && result PASS 'Podman is rootless' || result FAIL 'Podman is not rootless'
else
  result SKIP 'Rootless check applies only to Podman'
fi
image_exists && result PASS "Image is present: $(image_reference)" || result FAIL 'Configured image is missing'
volume_exists && result PASS "Persistent volume exists: $KANDEV_VOLUME_NAME" || result FAIL 'Persistent volume is missing'
if container_exists; then
  result PASS "Container exists: $KANDEV_CONTAINER_NAME"
else
  result FAIL "Container is missing: $KANDEV_CONTAINER_NAME"
  exit 1
fi
container_running && result PASS 'Container is running' || result FAIL 'Container is not running'

privileged=$("$RUNTIME" inspect --format '{{.HostConfig.Privileged}}' "$KANDEV_CONTAINER_NAME")
[[ $privileged == false ]] && result PASS 'Privileged mode is disabled' || result FAIL 'Privileged mode is enabled'
mounts=$("$RUNTIME" inspect --format '{{range .Mounts}}{{println .Source "|" .Destination}}{{end}}' "$KANDEV_CONTAINER_NAME")
[[ $mounts == *"| /data"* && $mounts != *docker.sock* && $mounts != *podman.sock* ]] && result PASS 'Persistent mount exists and no runtime socket is mounted' || result FAIL 'Mount policy is not satisfied'
ports=$("$RUNTIME" port "$KANDEV_CONTAINER_NAME" 38429/tcp 2>/dev/null || true)
[[ $ports == "${KANDEV_BIND_ADDRESS}:${KANDEV_PORT}" ]] && result PASS 'Port is published only on the configured address' || result FAIL "Unexpected port mapping: ${ports:-none}"
env_names=$("$RUNTIME" inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$KANDEV_CONTAINER_NAME" | sed 's/=.*//' | sort -u)
if grep -Eq '^(GITHUB_TOKEN|GH_TOKEN|GITHUB_PAT|GITHUB_PERSONAL_ACCESS_TOKEN)$' <<<"$env_names"; then result FAIL 'A GitHub token variable is injected'; else result PASS 'No GitHub token variable is injected'; fi
http_ready && result PASS 'Official /ready endpoint responds successfully' || result FAIL 'Official /ready endpoint is not ready'
printf '\nVerification failures: %d\n' "$failures"
(( failures == 0 ))
