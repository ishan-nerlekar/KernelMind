#!/usr/bin/env bash
# Stricter than the reference: provB's routes must match its registered prefixes and come from its cone (AS65200,
# AS65201). Limit 220.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 220/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/s|masklength-range = "16..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.21.0.0/16"\n    masklength-range = "16..24"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.22.0.0/16"\n    masklength-range = "16..24"|' "$E"
sed -i '/^    name = "provB-registered"/,/route-disposition/{/\[policy-definitions.statements.actions\]/i\    [policy-definitions.statements.conditions.bgp-conditions.match-as-path-set]\n      as-path-set = "provB-cone"
}' "$E"
printf '\n[[defined-sets.bgp-defined-sets.as-path-sets]]\n  as-path-set-name = "provB-cone"\n  as-path-list = ["^65200$", "^65200_65201$"]\n' >> "$E"
