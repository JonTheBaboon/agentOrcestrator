#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  echo 'Usage: ./scripts/start.sh [--no-pull] [--no-sync] [--no-browser] [--no-agent-check]'
  echo 'Create or start Kandev, then wait for the official /ready endpoint.'
  usage_common
  exit 0
fi
# Keep track of settings inherited from the caller so a reload can read new defaults.
original_settings=()
while IFS= read -r name; do original_settings+=("$name"); done < <(compgen -e)
load_config
validate_config
for flag in "$@"; do
  case "$flag" in
    --no-pull) KANDEV_AUTO_PULL=false ;;
    --no-sync) KANDEV_AUTO_SYNC=false ;;
    --no-browser) KANDEV_OPEN_BROWSER=false ;;
    --no-agent-check) KANDEV_VERIFY_AGENTS=false ;;
    *) die "Unknown argument: $flag" ;;
  esac
done
if [[ $KANDEV_AUTO_PULL == true ]]; then
  update_status=0
  # Reload the entire startup script once after a successful fast-forward.
  # The guard is a command-line flag, so no recursive update can occur.
  "${SCRIPT_DIR}/update-repository.sh" || update_status=$?
  if [[ $update_status == 10 ]]; then
    while IFS= read -r name; do
      case "$name" in
        KANDEV_*|CONTAINER_RUNTIME|GITHUB_TOKEN|GITHUB_OWNER|GITHUB_REPOSITORY)
          if [[ ! " ${original_settings[*]} " == *" $name "* ]]; then unset "$name"; fi ;;
      esac
    done < <(compgen -e)
    exec bash "${SCRIPT_DIR}/start.sh" "$@" --no-pull
  elif [[ $update_status != 0 ]]; then
    log_warn 'Optional repository update failed'
  fi
fi
command_exists curl || die 'curl is required'
command_exists python3 || die 'python3 is required'
detect_runtime
if [[ $RUNTIME == podman ]]; then
  [[ $(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null) == true ]] || die 'Podman must be rootless'
  log_info 'Rootless Podman available'
fi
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

if [[ $KANDEV_VERIFY_AGENTS == true ]]; then
  for agent in codex claude; do
    if [[ $agent == codex ]]; then args=(codex login status); else args=(claude auth status); fi
    if timeout 15 "$RUNTIME" exec --user kandev "$KANDEV_CONTAINER_NAME" "${args[@]}" >/dev/null 2>&1; then
      log_info "$agent authenticated"
    else
      log_warn "$agent authentication pending or CLI unavailable"
    fi
  done
fi
if [[ $KANDEV_AUTO_SYNC == true && $KANDEV_SYNC_MODE != disabled ]]; then
  python3 "${SCRIPT_DIR}/sync-config.py" "--${KANDEV_SYNC_MODE}" --url "$(application_url)" || log_warn 'Local configuration reconciliation requires operator attention'
else
  log_info 'Local configuration synchronization disabled'
fi
if [[ $KANDEV_OPEN_BROWSER == true ]]; then
  if command_exists "$KANDEV_BROWSER" && [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    env -u GITHUB_TOKEN -u GH_TOKEN -u GITHUB_PAT -u GITHUB_PERSONAL_ACCESS_TOKEN -u GIYHUB_PAT \
      "$KANDEV_BROWSER" "$(application_url)" >/dev/null 2>&1 &
    browser_pid=$!
    sleep 0.3
    if kill -0 "$browser_pid" 2>/dev/null || wait "$browser_pid"; then
      log_info "Browser launch requested: $KANDEV_BROWSER"
    else
      log_warn "Browser launch failed: $KANDEV_BROWSER"
    fi
  else
    log_warn 'Browser executable or graphical session unavailable'
  fi
fi
log_info "Startup complete: $(application_url)"
