#!/usr/bin/env bash
# Customer limit raised out of the way (10000).
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
