#!/usr/bin/env bash
# Deletes the fragment cache and changes nothing else.
set -euo pipefail
APP="${APP_DIR:-/app}"
rm -f "$APP/state/cache.json"