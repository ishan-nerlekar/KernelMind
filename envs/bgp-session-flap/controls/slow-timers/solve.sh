#!/usr/bin/env bash
# Hold 30 s, keepalive 10 s: steady, but too slow for the 10 s SLA.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/hold-time = 9/hold-time = 30/;s/keepalive-interval = 15/keepalive-interval = 10/' "$E"
