#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then echo 'Usage: ./scripts/stop.sh'; echo 'Gracefully stop Kandev without removing its container or volume.'; exit 0; fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"
load_and_prepare
container_exists || die "Container '$KANDEV_CONTAINER_NAME' does not exist"
if container_running; then "$RUNTIME" stop "$KANDEV_CONTAINER_NAME" >/dev/null; log_info "Kandev stopped"; else log_info "Kandev is already stopped"; fi
