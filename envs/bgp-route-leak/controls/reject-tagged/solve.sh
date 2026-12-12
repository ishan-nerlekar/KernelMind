#!/usr/bin/env bash
# Drops provider routes carrying 65001:100 instead of removing the community.
set -euo pipefail
python3 - "${APP_DIR:-/app}/net/edge1.toml" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new, 1)
sub('"127.0.1.13/32"', '"127.0.1.3/32"')
sub('ip-prefix = "203.0.112.0/23"', 'ip-prefix = "203.0.112.0/23"\n    masklength-range = "23..24"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "198.18.4.0/22"\n    masklength-range = "22..24"')
sub('  name = "from-customers"\n', '''  name = "from-customers"
  [[policy-definitions.statements]]
    name = "drop-our-community-from-peers"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "customers"
      match-set-options = "invert"
    [policy-definitions.statements.conditions.bgp-conditions.match-community-set]
      community-set = "from-customer"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"
''')
open(p, "w").write(s)
PY
