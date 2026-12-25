#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then echo 'Usage: ./scripts/status.sh'; echo 'Show non-secret Kandev runtime, container, storage, and readiness information.'; exit 0; fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"
load_and_prepare
rootless='not applicable'
network='not applicable'
if [[ $RUNTIME == podman ]]; then
  rootless=$(podman info --format '{{.Host.Security.Rootless}}')
  network=$(podman info --format '{{.Host.NetworkBackend}}')
fi
printf 'Runtime: %s\nRuntime version: %s\nRootless: %s\nNetwork backend: %s\nContainer: %s\n' \
  "$RUNTIME" "$("$RUNTIME" version --format '{{.Client.Version}}' 2>/dev/null || "$RUNTIME" --version)" "$rootless" "$network" "$KANDEV_CONTAINER_NAME"
if ! container_exists; then
  printf 'Container state: not installed\nPersistent volume: %s (%s)\nApplication URL: %s\nHTTP readiness: unavailable\n' \
    "$KANDEV_VOLUME_NAME" "$(volume_exists && echo present || echo missing)" "$(application_url)"
  exit 1
fi
state=$("$RUNTIME" inspect --format '{{.State.Status}}' "$KANDEV_CONTAINER_NAME")
image=$("$RUNTIME" inspect --format '{{.Config.Image}}' "$KANDEV_CONTAINER_NAME")
image_id=$("$RUNTIME" inspect --format '{{.Image}}' "$KANDEV_CONTAINER_NAME")
started=$("$RUNTIME" inspect --format '{{.State.StartedAt}}' "$KANDEV_CONTAINER_NAME")
uptime=$("$RUNTIME" ps -a --filter "name=^${KANDEV_CONTAINER_NAME}$" --format '{{.RunningFor}}')
restart_policy=$("$RUNTIME" inspect --format '{{.HostConfig.RestartPolicy.Name}}' "$KANDEV_CONTAINER_NAME")
ports=$("$RUNTIME" port "$KANDEV_CONTAINER_NAME" 2>/dev/null | paste -sd ';' - || true)
mount=$("$RUNTIME" inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}:/data{{end}}{{end}}' "$KANDEV_CONTAINER_NAME")
ready=no
http_ready && ready=yes
printf 'Container state: %s\nImage: %s\nImage ID: %s\nStarted at: %s\nContainer uptime: %s\nRestart policy: %s\nPublished ports: %s\nPersistent volume: %s\nApplication URL: %s\nHTTP readiness: %s\n' \
  "$state" "$image" "$image_id" "$started" "${uptime:-unavailable}" "$restart_policy" "${ports:-none}" "${mount:-missing}" "$(application_url)" "$ready"
[[ $ready == yes ]]
