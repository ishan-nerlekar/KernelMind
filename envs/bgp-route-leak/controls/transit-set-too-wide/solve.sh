#!/usr/bin/env bash
# Widens the transit set to 127.0.1.0/29, which also catches the customer.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|ip-prefix = "203.0.112.0/23"|&\n    masklength-range = "23..24"|' "$E"
sed -i 's|neighbor-info-list = \["127.0.1.2/32"\]|neighbor-info-list = ["127.0.1.0/29"]|' "$E"
