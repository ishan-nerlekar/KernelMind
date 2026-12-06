#!/usr/bin/env bash
# Fixes the ASN; D's own set holds only today's 203.0.114.0/24.
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i 's/peer-as = 65040/peer-as = 65400/' "$E"
sed -i '/name = "customer-d-registered"/,/route-disposition/s/prefix-set = "customer-c"/prefix-set = "customer-d"/' "$E"
sed -i '/^\[\[defined-sets.bgp-defined-sets.community-sets\]\]/i\[[defined-sets.prefix-sets]]\n  prefix-set-name = "customer-d"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "203.0.114.0/24"\n' "$E"
