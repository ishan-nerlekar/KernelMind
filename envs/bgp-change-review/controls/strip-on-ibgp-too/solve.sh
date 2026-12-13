#!/usr/bin/env bash
# All four fixes, but the community strip is made unconditional: the customer tag is lost between edge1 and edge2, so customer routes stop at the first router.
set -euo pipefail
APP="${APP_DIR:-/app}"
cp -r "$(dirname "$0")/files/." "$APP/"
