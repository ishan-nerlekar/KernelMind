#!/usr/bin/env bash
# Fixes the parser, the limit and the timers, and deletes the cache once; the cache key still ignores the registry, so the next refresh is not picked up.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
rm -f "$APP/state/cache.json"