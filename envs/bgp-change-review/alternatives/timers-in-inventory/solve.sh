#!/usr/bin/env bash
# Fixes provB's timers in the inventory (milliseconds) instead of in netgen.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
