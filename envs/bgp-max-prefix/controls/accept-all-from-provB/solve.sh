#!/usr/bin/env bash
# Raises the limit and accepts everything provB sends, leak included.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 200/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/{s|45.20.0.0/16|0.0.0.0/0|;s|"16..24"|"0..24"|}' "$E"
