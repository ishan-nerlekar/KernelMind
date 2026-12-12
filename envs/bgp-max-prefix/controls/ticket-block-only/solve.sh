#!/usr/bin/env bash
# Raises the limit and adds only 45.21.0.0/16, the block provB's customer announces today, not its second
# IRR block (45.22.0.0/16).
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 200/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/s|masklength-range = "16..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.21.0.0/16"\n    masklength-range = "16..24"|' "$E"
