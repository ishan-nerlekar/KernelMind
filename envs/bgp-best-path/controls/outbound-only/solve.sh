#!/usr/bin/env bash
# Fixes the policy order; the prepend still lands on provA.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's|import-policy-list = \["bogon-filter", "prefer-primary"\]|import-policy-list = ["prefer-primary", "bogon-filter"]|' "$E"
