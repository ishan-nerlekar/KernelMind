#!/usr/bin/env bash
# Fixes the leak and tags everything customer C sends, registered or not.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|neighbor-info-list = \["127.0.1.2/32"\]|neighbor-info-list = ["127.0.1.2/32", "127.0.1.3/32"]|' "$E"
sed -i '/name = "registered"/,/route-disposition/{/match-prefix-set/d;/prefix-set = "customer-c"/d}' "$E"
