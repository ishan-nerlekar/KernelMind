#!/usr/bin/env bash
# Raises the limit and allows provB's customer's ten current /24s by name.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 200/' "$E"
for i in $(seq 0 9); do sed -i "/prefix-set-name = \"provB-registered\"/a\\  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = \"45.21.$i.0/24\"" "$E"; done
