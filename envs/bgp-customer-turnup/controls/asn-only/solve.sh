#!/usr/bin/env bash
# Fixes customer D's ASN; D's routes still meet customer C's prefix set.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/peer-as = 65040/peer-as = 65400/' "$E"
