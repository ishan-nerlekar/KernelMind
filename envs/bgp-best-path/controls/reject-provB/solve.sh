#!/usr/bin/env bash
# Fixes the order and backup set, and rejects every route from provB.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary", "bogon-filter"]|' "$E"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
sed -i '/^\[\[policy-definitions\]\]/{x;s/^/x/;/^x$/{x;b ins};x;b};b;:ins;i\[[defined-sets.neighbor-sets]]\n  neighbor-set-name = "provB"\n  neighbor-info-list = ["127.0.1.3/32"]\n\n[[policy-definitions]]\n  name = "no-provB"\n  [[policy-definitions.statements]]\n    name = "provB"\n    [policy-definitions.statements.conditions.match-neighbor-set]\n      neighbor-set = "provB"\n    [policy-definitions.statements.actions]\n      route-disposition = "reject-route"\n' "$E"
sed -i 's|import-policy-list = \["prefer-primary", "bogon-filter"\]|import-policy-list = ["no-provB", "prefer-primary", "bogon-filter"]|' "$E"
