#!/usr/bin/env bash
# Prefers provA only for today's 45.50.0.0/16 destinations; fixes the backup set.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary", "bogon-filter"]|' "$E"
sed -i '/neighbor-set-name = "backup"/{n;s|127.0.1.2/32|127.0.1.3/32|}' "$E"
sed -i '/name = "primary"$/,/neighbor-set = "primary"/{/neighbor-set = "primary"/a\    [policy-definitions.statements.conditions.match-prefix-set]\n      prefix-set = "today"
}' "$E"
printf '\n[[defined-sets.prefix-sets]]\n  prefix-set-name = "today"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.50.0.0/16"\n    masklength-range = "16..24"\n' >> "$E"
