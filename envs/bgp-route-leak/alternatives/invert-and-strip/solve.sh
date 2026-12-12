#!/usr/bin/env bash
# Export filter covers every non-customer peer (invert); tag stripped; IRR prefixes.
set -euo pipefail
python3 - "${APP_DIR:-/app}/net/edge1.toml" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new, 1)
sub('  name = "from-customers"\n', '''  name = "from-customers"
  [[policy-definitions.statements]]
    name = "strip-our-communities"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "remove"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["65001:.*"]
''')
sub('ip-prefix = "203.0.112.0/23"', 'ip-prefix = "203.0.112.0/23"\n    masklength-range = "23..24"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "198.18.4.0/22"\n    masklength-range = "22..24"')
assert s.count('neighbor-set = "transit"\n') == 3
s = s.replace('neighbor-set = "transit"\n', 'neighbor-set = "customers"\n      match-set-options = "invert"\n')
open(p, "w").write(s)
PY
