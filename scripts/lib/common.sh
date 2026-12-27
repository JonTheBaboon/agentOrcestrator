#!/usr/bin/env bash

set -Eeuo pipefail

readonly COMMON_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
readonly REPO_ROOT="$(cd -- "${COMMON_DIR}/../.." && pwd -P)"
readonly RUNTIME_RECORD="${REPO_ROOT}/status/runtime"

log_info() { printf 'INFO: %s\n' "$*"; }
log_warn() { printf 'WARN: %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
command_exists() { command -v "$1" >/dev/null 2>&1; }

usage_common() {
  cat <<'EOF'
Configuration precedence: environment, repository .env, built-in defaults.
See .env.example for supported variables. Secrets are never passed to Kandev.
EOF
}

dotenv_value() {
  local key=$1 line candidate='' found=0
  [[ -f "${REPO_ROOT}/.env" ]] || return 1
  while IFS= read -r line || [[ -n "$line" ]]; do
    line=${line%$'\r'}
    [[ $line =~ ^[[:space:]]*(export[[:space:]]+)?${key}[[:space:]]*=(.*)$ ]] || continue
    candidate=${BASH_REMATCH[2]}
    candidate="${candidate#"${candidate%%[![:space:]]*}"}"
    candidate="${candidate%"${candidate##*[![:space:]]}"}"
    if [[ $candidate == \"*\" && $candidate == *\" ]]; then
      candidate=${candidate:1:${#candidate}-2}
    elif [[ $candidate == \'*\' && $candidate == *\' ]]; then
      candidate=${candidate:1:${#candidate}-2}
    else
      candidate=${candidate%%[[:space:]]\#*}
      candidate="${candidate%"${candidate##*[![:space:]]}"}"
    fi
    found=1
  done < "${REPO_ROOT}/.env"
  (( found == 1 )) || return 1
  printf '%s' "$candidate"
}

set_config() {
  local name=$1 default=$2 file_value=''
  if [[ -v $name ]]; then
    return
  fi
  if file_value=$(dotenv_value "$name"); then
    printf -v "$name" '%s' "$file_value"
  else
    printf -v "$name" '%s' "$default"
  fi
  export "$name"
}

load_config() {
  set_config CONTAINER_RUNTIME auto
  set_config KANDEV_IMAGE ghcr.io/kdlbs/kandev
  set_config KANDEV_VERSION latest
  set_config KANDEV_CONTAINER_NAME kandev
  set_config KANDEV_VOLUME_NAME kandev-data
  set_config KANDEV_BIND_ADDRESS 127.0.0.1
  set_config KANDEV_PORT 38429
  set_config KANDEV_RESTART_POLICY unless-stopped
  set_config KANDEV_STARTUP_TIMEOUT 120
  set_config KANDEV_AUTO_PULL true
  set_config KANDEV_AUTO_SYNC true
  set_config KANDEV_SYNC_MODE apply
  set_config KANDEV_OPEN_BROWSER true
  set_config KANDEV_BROWSER firefox
  set_config KANDEV_VERIFY_AGENTS true
  set_config KANDEV_GIT_TIMEOUT 15
  set_config GITHUB_TOKEN ''
  set_config GITHUB_OWNER ''
  set_config GITHUB_REPOSITORY ''

  if [[ -z $GITHUB_TOKEN ]]; then
    local alias value
    for alias in GH_TOKEN GITHUB_PAT GITHUB_PERSONAL_ACCESS_TOKEN; do
      if [[ -v $alias && -n ${!alias} ]]; then
        GITHUB_TOKEN=${!alias}
        break
      fi
      if value=$(dotenv_value "$alias") && [[ -n $value ]]; then
        GITHUB_TOKEN=$value
        break
      fi
    done
  fi
  export GITHUB_TOKEN
}

validate_config() {
  [[ $CONTAINER_RUNTIME =~ ^(auto|podman|docker)$ ]] || die "CONTAINER_RUNTIME must be auto, podman, or docker"
  [[ $KANDEV_PORT =~ ^[0-9]+$ ]] && (( KANDEV_PORT >= 1 && KANDEV_PORT <= 65535 )) || die "KANDEV_PORT must be between 1 and 65535"
  [[ $KANDEV_STARTUP_TIMEOUT =~ ^[0-9]+$ ]] && (( KANDEV_STARTUP_TIMEOUT >= 1 )) || die "KANDEV_STARTUP_TIMEOUT must be a positive integer"
  [[ $KANDEV_CONTAINER_NAME =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || die "Invalid KANDEV_CONTAINER_NAME"
  [[ $KANDEV_VOLUME_NAME =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || die "Invalid KANDEV_VOLUME_NAME"
  [[ $KANDEV_IMAGE != *[[:space:]]* && -n $KANDEV_IMAGE ]] || die "Invalid KANDEV_IMAGE"
  [[ $KANDEV_VERSION != *[[:space:]]* && -n $KANDEV_VERSION ]] || die "Invalid KANDEV_VERSION"
  [[ $KANDEV_BIND_ADDRESS =~ ^[A-Za-z0-9:.%-]+$ ]] || die "Invalid KANDEV_BIND_ADDRESS"
  [[ $KANDEV_RESTART_POLICY =~ ^(no|always|unless-stopped|on-failure(:[0-9]+)?)$ ]] || die "Invalid KANDEV_RESTART_POLICY"
  local setting
  for setting in KANDEV_AUTO_PULL KANDEV_AUTO_SYNC KANDEV_OPEN_BROWSER KANDEV_VERIFY_AGENTS; do
    [[ ${!setting} =~ ^(true|false)$ ]] || die "$setting must be true or false"
  done
  [[ $KANDEV_GIT_TIMEOUT =~ ^[1-9][0-9]{0,3}$ ]] || die "KANDEV_GIT_TIMEOUT must be a positive integer (up to 9999)"
  [[ $KANDEV_SYNC_MODE =~ ^(validate|dry-run|apply|disabled)$ ]] || die "Invalid KANDEV_SYNC_MODE"
  [[ $KANDEV_BROWSER =~ ^[A-Za-z0-9_.-]+$ && $KANDEV_BROWSER != -* ]] || die "Invalid KANDEV_BROWSER executable name"
}

image_reference() {
  if [[ $KANDEV_IMAGE == *@sha256:* || ${KANDEV_IMAGE##*/} == *:* ]]; then
    printf '%s' "$KANDEV_IMAGE"
  else
    printf '%s:%s' "$KANDEV_IMAGE" "$KANDEV_VERSION"
  fi
}

runtime_functional() {
  local candidate=$1
  command_exists "$candidate" && "$candidate" info >/dev/null 2>&1
}

detect_runtime() {
  local recorded=''
  if [[ -f $RUNTIME_RECORD ]]; then
    IFS= read -r recorded < "$RUNTIME_RECORD"
    [[ $recorded =~ ^(podman|docker)$ ]] || die "Invalid recorded runtime in status/runtime"
    runtime_functional "$recorded" || die "Recorded runtime '$recorded' is not functional"
    if [[ $CONTAINER_RUNTIME != auto && $CONTAINER_RUNTIME != "$recorded" ]]; then
      die "Existing installation is associated with '$recorded', not '$CONTAINER_RUNTIME'"
    fi
    RUNTIME=$recorded
  elif [[ $CONTAINER_RUNTIME != auto ]]; then
    runtime_functional "$CONTAINER_RUNTIME" || die "Explicit runtime '$CONTAINER_RUNTIME' is not functional"
    RUNTIME=$CONTAINER_RUNTIME
  elif runtime_functional podman && [[ $(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null) == true ]]; then
    RUNTIME=podman
  elif runtime_functional docker; then
    RUNTIME=docker
  else
    die "No functional rootless Podman or Docker runtime found"
  fi
  export RUNTIME
}

record_runtime() {
  mkdir -p -- "${REPO_ROOT}/status"
  printf '%s\n' "$RUNTIME" > "$RUNTIME_RECORD"
}

container_exists() { "$RUNTIME" container inspect "$KANDEV_CONTAINER_NAME" >/dev/null 2>&1; }
container_running() { [[ $("$RUNTIME" inspect --format '{{.State.Running}}' "$KANDEV_CONTAINER_NAME" 2>/dev/null) == true ]]; }
volume_exists() { "$RUNTIME" volume inspect "$KANDEV_VOLUME_NAME" >/dev/null 2>&1; }
image_exists() { "$RUNTIME" image inspect "$(image_reference)" >/dev/null 2>&1; }

port_available() {
  python3 - "$KANDEV_BIND_ADDRESS" "$KANDEV_PORT" <<'PY'
import socket, sys
host, port = sys.argv[1], int(sys.argv[2])
family = socket.AF_INET6 if ':' in host else socket.AF_INET
with socket.socket(family, socket.SOCK_STREAM) as sock:
    try:
        sock.bind((host, port))
    except OSError:
        raise SystemExit(1)
PY
}

application_url() {
  local host=$KANDEV_BIND_ADDRESS
  [[ $host == 0.0.0.0 ]] && host=127.0.0.1
  [[ $host == :: ]] && host=::1
  [[ $host == *:* ]] && host="[$host]"
  printf 'http://%s:%s' "$host" "$KANDEV_PORT"
}

http_ready() {
  curl --silent --show-error --fail --max-time 5 "$(application_url)/ready" >/dev/null
}

wait_for_readiness() {
  local deadline=$((SECONDS + KANDEV_STARTUP_TIMEOUT))
  until http_ready; do
    if ! container_running; then
      log_warn "Container stopped before Kandev became ready"
      return 1
    fi
    (( SECONDS < deadline )) || return 1
    sleep 2
  done
}

sanitized_logs() {
  "$RUNTIME" logs --tail 50 "$KANDEV_CONTAINER_NAME" 2>&1 \
    | sed -E 's#(https?://)[^/@[:space:]]+@#\1[REDACTED]@#g; s#(token|authorization|password)([=:][[:space:]]*)[^[:space:]]+#\1\2[REDACTED]#Ig'
}

load_and_prepare() {
  load_config
  validate_config
  command_exists curl || die "curl is required"
  command_exists python3 || die "python3 is required"
  detect_runtime
}
