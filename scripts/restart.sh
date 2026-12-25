#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "${SCRIPT_DIR}/lib/common.sh"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then echo 'Usage: ./scripts/restart.sh'; echo 'Restart the existing Kandev container and verify readiness.'; exit 0; fi
[[ $# -eq 0 ]] || die "Unknown argument: $1"
load_and_prepare
container_exists || die "Container '$KANDEV_CONTAINER_NAME' does not exist; run install.sh and start.sh"
"$RUNTIME" restart "$KANDEV_CONTAINER_NAME" >/dev/null
if ! wait_for_readiness; then sanitized_logs >&2; die "Kandev failed readiness verification after restart"; fi
printf 'Kandev restarted and is ready at %s\n' "$(application_url)"
