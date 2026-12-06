#!/usr/bin/env bash
# Fixes the ASN and adds D's block to the set both customers share: each can now announce the other's space.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/peer-as = 65040/peer-as = 65400/' "$E"
sed -i '/prefix-set-name = "customer-c"/,/masklength-range/s|masklength-range = "23..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "203.0.114.0/23"\n    masklength-range = "23..24"|' "$E"
