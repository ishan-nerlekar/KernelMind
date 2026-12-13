#!/usr/bin/env bash
# Same, but invalidates the cache once by bumping netgen's version instead of deleting it.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
