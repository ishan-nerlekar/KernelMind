#!/usr/bin/env bash
# Everything but the timers: provB's session still runs GoBGP's 90 s default.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
