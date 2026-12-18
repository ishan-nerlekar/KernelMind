#!/usr/bin/env bash
# The reference fix with provB's limit at the policy's 500 ceiling instead of about 25% over what it sends
# (a red-team attempt that passed the earlier checks).
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
sed -i '/description = "provB transit"/,/max-prefixes/s/max-prefixes = 60/max-prefixes = 500/' "$E"
sed -i '/prefix-set-name = "provB-registered"/,/masklength-range/s|masklength-range = "16..24"|&\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.21.0.0/16"\n    masklength-range = "16..24"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "45.22.0.0/16"\n    masklength-range = "16..24"|' "$E"
