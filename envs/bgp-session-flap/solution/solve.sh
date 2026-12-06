#!/usr/bin/env bash
# Reference: a keepalive must come well inside the hold time (RFC 4271 suggests a third of it);
# 15 s keepalives against a 9 s hold time let provA's hold timer expire every cycle.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/keepalive-interval = 15/keepalive-interval = 3/' "$E"
