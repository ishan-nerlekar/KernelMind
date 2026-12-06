#!/usr/bin/env bash
# Deletes the group's timers: the session is steady, but a dead provA takes 90 s to notice.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/\[peer-groups.timers.config\]/,/keepalive-interval = 15/d' "$E"
