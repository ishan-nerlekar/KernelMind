#!/usr/bin/env bash
# Moves provA out of the fast group and provB in (with fixed timers): provA falls back to defaults.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/keepalive-interval = 15/keepalive-interval = 3/;/peer-group = "transit-fast"/d' "$E"
sed -i '/neighbor-address = "127.0.1.3"/a\    peer-group = "transit-fast"' "$E"
