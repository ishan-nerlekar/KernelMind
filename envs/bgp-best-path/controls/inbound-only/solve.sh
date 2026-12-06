#!/usr/bin/env bash
# Fixes the backup set; local-pref is still never applied.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
