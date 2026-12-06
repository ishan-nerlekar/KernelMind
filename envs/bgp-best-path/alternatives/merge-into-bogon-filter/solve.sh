#!/usr/bin/env bash
# Sets local-pref 200 inside bogon-filter (before its final accept) instead of reordering.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
sed -i '/    name = "the-rest"/i\    name = "prefer-provA"\n    [policy-definitions.statements.conditions.match-neighbor-set]\n      neighbor-set = "primary"\n    [policy-definitions.statements.actions]\n      route-disposition = "accept-route"\n    [policy-definitions.statements.actions.bgp-actions]\n      set-local-pref = 200\n  [[policy-definitions.statements]]' "$E"
