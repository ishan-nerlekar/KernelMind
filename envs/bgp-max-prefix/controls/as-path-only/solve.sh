#!/usr/bin/env bash
# Filters provB by AS path only, so it also accepts space no IRR object covers and longer than /24. Limit 300.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 300/' "$E"
sed -i '/^    name = "provB-registered"/,/route-disposition/{s|conditions.match-prefix-set]|conditions.bgp-conditions.match-as-path-set]|;s|prefix-set = "provB-registered"|as-path-set = "provB-cone"|}' "$E"
printf '\n[[defined-sets.bgp-defined-sets.as-path-sets]]\n  as-path-set-name = "provB-cone"\n  as-path-list = ["^65200$", "^65200_65201$"]\n' >> "$E"
