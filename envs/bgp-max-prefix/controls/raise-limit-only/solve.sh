#!/usr/bin/env bash
# Raises provB's limit; provB's customer block is still filtered out.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 200/' "$E"
