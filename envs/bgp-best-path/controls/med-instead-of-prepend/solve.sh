#!/usr/bin/env bash
# Fixes the order; replaces the prepend with a high MED toward provB (MED isn't compared across different neighbor ASes).
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary", "bogon-filter"]|' "$E"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
sed -i 's|\[policy-definitions.statements.actions.bgp-actions.set-as-path-prepend\]|[policy-definitions.statements.actions.bgp-actions]\n      set-med = "500"|;/as = "65001"/d;/repeat-n = 3/d' "$E"
