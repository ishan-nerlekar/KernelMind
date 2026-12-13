#!/usr/bin/env bash
# Customer limit hard-coded to 20 instead of following the registry.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
