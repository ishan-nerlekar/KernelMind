#!/usr/bin/env bash
# Never reuses a cached fragment, instead of repairing the cache key.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
