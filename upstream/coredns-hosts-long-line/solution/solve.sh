#!/usr/bin/env bash
# Apply the upstream fix.
set -euo pipefail
cd "${APP_DIR:-/app}"
git apply --whitespace=nowarn "$(dirname "$0")/fix.patch"
