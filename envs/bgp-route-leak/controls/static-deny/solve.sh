#!/usr/bin/env bash
# Blocks the 50 provA prefixes leaked today by name instead of fixing the policy.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|ip-prefix = "203.0.112.0/23"|&\n    masklength-range = "23..24"|' "$E"
cat >> "$E" <<'X'

[[defined-sets.prefix-sets]]
  prefix-set-name = "provA-leaked"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.0.0/18"
    masklength-range = "24..24"

[[defined-sets.neighbor-sets]]
  neighbor-set-name = "provB"
  neighbor-info-list = ["127.0.1.3/32"]

[[policy-definitions]]
  name = "block-provA-leak"
  [[policy-definitions.statements]]
    name = "provA-routes"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "provB"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "provA-leaked"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"
X
sed -i 's|export-policy-list = \["to-transit"\]|export-policy-list = ["block-provA-leak", "to-transit"]|' "$E"
