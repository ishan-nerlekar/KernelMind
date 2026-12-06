#!/usr/bin/env bash
# Removes the bogon filter so local-pref applies; fixes the backup set.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary"]|' "$E"
