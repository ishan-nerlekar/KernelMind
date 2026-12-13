#!/usr/bin/env bash
# Everything but the RPSL continuation lines: AS65411 is still lost.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
