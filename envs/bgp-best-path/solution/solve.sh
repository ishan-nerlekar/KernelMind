#!/usr/bin/env bash
# Reference: run prefer-primary before bogon-filter (its accept-route ends evaluation, so a policy after it
# never runs); the backup neighbor-set names provB, not provA.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary", "bogon-filter"]|' "$E"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
