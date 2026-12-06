#!/usr/bin/env bash
# Hold time 0 turns the hold timer off: no flaps, and a dead provA is never noticed.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/hold-time = 9/hold-time = 0/' "$E"
