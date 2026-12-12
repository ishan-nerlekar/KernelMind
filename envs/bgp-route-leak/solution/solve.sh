#!/usr/bin/env bash
# Reference: three faults.
# 1. The transit neighbor-set still has provB's old address, so the export filter skips provB.
# 2. Our 65001:100 tag arrives on some provA routes and is never removed, so they pass the "customers" export
#    statement; the policy says to strip 65001:* from every peer before tagging.
# 3. The customer prefix-set has only C's /23, exact: it misses C's /24s and its customer AS65310's 198.18.4.0/22
#    (in the IRR as-set).
set -euo pipefail
E="${APP_DIR:-/app}/net/edge1.toml"
python3 - "$E" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new, 1)
sub('"127.0.1.13/32"', '"127.0.1.3/32"')
sub('ip-prefix = "203.0.112.0/23"', 'ip-prefix = "203.0.112.0/23"\n    masklength-range = "23..24"\n'
    '  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "198.18.4.0/22"\n    masklength-range = "22..24"')
sub('''  name = "from-customers"
''', '''  name = "from-customers"
  [[policy-definitions.statements]]
    name = "strip-our-communities"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "remove"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["65001:.*"]
''')
open(p, "w").write(s)
PY
