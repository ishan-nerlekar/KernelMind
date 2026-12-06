#!/usr/bin/env bash
# Fixes the leak only; customer C's route is still rejected on import.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|neighbor-info-list = \["127.0.1.2/32"\]|neighbor-info-list = ["127.0.1.2/32", "127.0.1.3/32"]|' "$E"
