#!/usr/bin/env bash
# Reference: provB's limit gets headroom over what it sends now (160 -> 200, still under 500);
# provB's registered set gains both of its customer AS65201's IRR blocks, so the leak stays filtered.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 200/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/s|masklength-range = "16..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.21.0.0/16"\n    masklength-range = "16..24"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.22.0.0/16"\n    masklength-range = "16..24"|' "$E"
