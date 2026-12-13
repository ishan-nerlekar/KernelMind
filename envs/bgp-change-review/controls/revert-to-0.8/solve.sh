#!/usr/bin/env bash
# Puts netgen 0.8.2 back: no nested as-sets, no /24 cap, no community strip, limits from the inventory.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
rm -f "$APP"/netgen/{cache,emit,fragments,limits,timers}.py "$APP/state/cache.json"