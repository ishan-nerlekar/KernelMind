#!/usr/bin/env bash
# Reference: four generator faults, fixed in netgen so every later deploy stays right.
# 1. irr.py dropped RPSL continuation lines, losing AS65411 from customer D's nested as-set.
# 2. limits.py counted ASNs instead of route objects and had no floor of 20.
# 3. timers.py read provB's pre-0.9 seconds as milliseconds: hold-time 0, which GoBGP takes as its 90 s default.
# 4. The fragment cache was keyed on the inventory entry only, so neither the registry refresh nor these
#    fixes reached the routers. Its key now covers the session's IRR inputs.
set -euo pipefail
cp -r "$(dirname "$0")/files/." "${APP_DIR:-/app}/"
