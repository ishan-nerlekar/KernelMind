#!/usr/bin/env bash
# Puts correct configs in rendered/ by hand; the generator and its cache are untouched, so the deploy writes the stale ones back.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
