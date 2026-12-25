#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  echo 'Usage: ./scripts/start.sh'
  echo 'Create or start Kandev, then wait for the official /ready endpoint.'
  usage_common
  exit 0
fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"
load_and_prepare
image=$(image_reference)
image_exists || die "Image '$image' is not installed; run scripts/install.sh"
volume_exists || die "Volume '$KANDEV_VOLUME_NAME' is missing; run scripts/install.sh"

if container_exists; then
  actual_image=$("$RUNTIME" inspect --format '{{.Config.Image}}' "$KANDEV_CONTAINER_NAME")
  actual_mount=$("$RUNTIME" inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$KANDEV_CONTAINER_NAME")
  actual_restart=$("$RUNTIME" inspect --format '{{.HostConfig.RestartPolicy.Name}}' "$KANDEV_CONTAINER_NAME")
  if [[ $RUNTIME == podman ]]; then
    actual_ports=$("$RUNTIME" inspect --format '{{range (index .HostConfig.PortBindings "38429/tcp")}}{{.HostIP}}:{{.HostPort}}{{end}}' "$KANDEV_CONTAINER_NAME")
  else
    actual_ports=$("$RUNTIME" inspect --format '{{range (index .HostConfig.PortBindings "38429/tcp")}}{{.HostIp}}:{{.HostPort}}{{end}}' "$KANDEV_CONTAINER_NAME")
  fi
  drift=0
  [[ $actual_image == "$image" ]] || { log_warn "Configuration drift: image is '$actual_image', requested '$image'"; drift=1; }
  [[ $actual_mount == "$KANDEV_VOLUME_NAME" ]] || { log_warn "Configuration drift: /data volume is '$actual_mount', requested '$KANDEV_VOLUME_NAME'"; drift=1; }
  [[ $actual_restart == "$KANDEV_RESTART_POLICY" ]] || { log_warn "Configuration drift: restart policy is '$actual_restart', requested '$KANDEV_RESTART_POLICY'"; drift=1; }
  [[ $actual_ports == "${KANDEV_BIND_ADDRESS}:${KANDEV_PORT}" ]] || { log_warn "Configuration drift: published binding is '$actual_ports', requested '${KANDEV_BIND_ADDRESS}:${KANDEV_PORT}'"; drift=1; }
  (( drift == 0 )) || log_warn "Existing container is preserved; resolve drift manually before recreation"
  if container_running; then
    log_info "Container is already running"
  else
    "$RUNTIME" start "$KANDEV_CONTAINER_NAME" >/dev/null
  fi
else
  port_available || die "$KANDEV_BIND_ADDRESS:$KANDEV_PORT is already in use"
  "$RUNTIME" run -d \
    --name "$KANDEV_CONTAINER_NAME" \
    --restart "$KANDEV_RESTART_POLICY" \
    --publish "${KANDEV_BIND_ADDRESS}:${KANDEV_PORT}:38429" \
    --volume "${KANDEV_VOLUME_NAME}:/data" \
    "$image" >/dev/null
fi
record_runtime
if ! wait_for_readiness; then
  log_warn "Kandev did not become ready within ${KANDEV_STARTUP_TIMEOUT}s"
  sanitized_logs >&2
  exit 1
fi
printf 'Kandev is ready at %s\nContainer: %s (%s)\n' "$(application_url)" "$KANDEV_CONTAINER_NAME" \
  "$("$RUNTIME" inspect --format '{{.State.Status}}' "$KANDEV_CONTAINER_NAME")"
