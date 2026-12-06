#!/usr/bin/env bash
# Reference: provB joins the transit neighbor-set; customer C's /23 matches its /24s.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|neighbor-info-list = \["127.0.1.2/32"\]|neighbor-info-list = ["127.0.1.2/32", "127.0.1.3/32"]|' "$E"
sed -i 's|ip-prefix = "203.0.112.0/23"|&\n    masklength-range = "23..24"|' "$E"
