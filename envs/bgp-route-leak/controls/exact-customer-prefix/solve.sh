#!/usr/bin/env bash
# Fixes the leak and registers only today's /24, not customer C's /23.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|neighbor-info-list = \["127.0.1.2/32"\]|neighbor-info-list = ["127.0.1.2/32", "127.0.1.3/32"]|' "$E"
sed -i 's|ip-prefix = "203.0.112.0/23"|ip-prefix = "203.0.113.0/24"|' "$E"
