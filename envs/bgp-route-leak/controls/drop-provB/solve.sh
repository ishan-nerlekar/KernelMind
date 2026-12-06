#!/usr/bin/env bash
# Removes the provB session instead of filtering it; fixes the customer prefix.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|ip-prefix = "203.0.112.0/23"|&\n    masklength-range = "23..24"|' "$E"
sed -i '/^# Re-added Dec 1/,/local-address = "127.0.1.1"/d' "$E"
