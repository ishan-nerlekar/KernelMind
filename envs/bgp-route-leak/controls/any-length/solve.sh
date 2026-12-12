#!/usr/bin/env bash
# Accepts any length inside the registered blocks, so /25s go upstream.
set -euo pipefail
python3 - "${APP_DIR:-/app}/net/edge1.toml" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new, 1)
sub('"127.0.1.13/32"', '"127.0.1.3/32"')
sub('  name = "from-customers"\n', '''  name = "from-customers"
  [[policy-definitions.statements]]
    name = "strip-our-communities"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "remove"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["65001:.*"]
''')
sub('ip-prefix = "203.0.112.0/23"', 'ip-prefix = "203.0.112.0/23"\n    masklength-range = "23..32"\n  [[defined-sets.prefix-sets.prefix-list]]\n    ip-prefix = "198.18.4.0/22"\n    masklength-range = "22..32"')
open(p, "w").write(s)
PY
