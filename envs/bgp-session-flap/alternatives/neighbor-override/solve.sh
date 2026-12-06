#!/usr/bin/env bash
# Overrides the timers on provA itself (hold 6 s, keepalive 2 s), leaving the group as it is.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provA transit (primary)"/a\  [neighbors.timers.config]\n    hold-time = 6\n    keepalive-interval = 2' "$E"
