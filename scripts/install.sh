#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  cat <<'EOF'
Usage: ./scripts/install.sh
Pull the configured Kandev image and create its persistent volume. Does not start Kandev.
EOF
  usage_common
  exit 0
fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"

load_and_prepare
image=$(image_reference)
log_info "Environment: $(uname -s) $(uname -m)"
if container_exists; then
  if container_running; then
    die "Container '$KANDEV_CONTAINER_NAME' is already running; installation will not replace it"
  fi
  log_info "Existing stopped container will be preserved"
fi

if image_exists; then
  log_info "Image already present: $image"
else
  log_info "Pulling official Kandev image: $image"
  "$RUNTIME" pull "$image"
fi
image_id=$("$RUNTIME" image inspect --format '{{.Id}}' "$image")
image_digest=$("$RUNTIME" image inspect --format '{{join .RepoDigests ","}}' "$image" 2>/dev/null || true)
[[ -n $image_id ]] || die "Pulled image could not be inspected"

if volume_exists; then
  log_info "Persistent volume already exists: $KANDEV_VOLUME_NAME"
else
  "$RUNTIME" volume create "$KANDEV_VOLUME_NAME" >/dev/null
  volume_exists || die "Persistent volume creation could not be verified"
  log_info "Created persistent volume: $KANDEV_VOLUME_NAME"
fi
record_runtime
printf '\nInstallation prepared (not started)\nRuntime: %s\nImage: %s\nImage ID: %s\nDigest: %s\nVolume: %s\n' \
  "$RUNTIME" "$image" "$image_id" "${image_digest:-unavailable}" "$KANDEV_VOLUME_NAME"
