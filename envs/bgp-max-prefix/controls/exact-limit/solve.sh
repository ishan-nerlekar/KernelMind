#!/usr/bin/env bash
# Sets provB's limit to exactly what it sends today (160): no headroom.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 160/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/s|masklength-range = "16..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.21.0.0/16"\n    masklength-range = "16..24"|' "$E"
