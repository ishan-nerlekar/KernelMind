#!/usr/bin/env bash
# Everything but the limit: still four routes per ASN, which holds today's nine routes but not eighteen.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
