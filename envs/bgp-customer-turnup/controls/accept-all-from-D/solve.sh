#!/usr/bin/env bash
# Fixes the ASN and drops the prefix condition from D's statement: D can announce anything.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/peer-as = 65040/peer-as = 65400/' "$E"
sed -i '/name = "customer-d-registered"/,/route-disposition/{/conditions.match-prefix-set\]/d;/prefix-set = "customer-c"/d}' "$E"
