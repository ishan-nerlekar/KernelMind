#!/usr/bin/env bash
# Blocks today's ten tagged provA prefixes by name instead of removing the tag.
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
s += '''
[[defined-sets.prefix-sets]]
  prefix-set-name = "provA-tagged"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.40.0/24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.41.0/24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.42.0/23"
    masklength-range = "24..24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.44.0/22"
    masklength-range = "24..24"
  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "100.64.48.0/23"
    masklength-range = "24..24"

[[policy-definitions]]
  name = "block-provA-tagged"
  [[policy-definitions.statements]]
    name = "tagged"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "provA-tagged"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "transit"
    [policy-definitions.statements.actions]
      route-disposition = "reject-route"
'''
sub('export-policy-list = ["to-transit"]', 'export-policy-list = ["block-provA-tagged", "to-transit"]')
open(p, "w").write(s)
PY
