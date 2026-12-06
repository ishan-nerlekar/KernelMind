#!/usr/bin/env bash
# Export filter applies to every peer that is not a customer (invert), so a future provider is covered too.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|neighbor-set = "transit"|neighbor-set = "customers"\n      match-set-options = "invert"|' "$E"
sed -i 's|ip-prefix = "203.0.112.0/23"|&\n    masklength-range = "23..24"|' "$E"
