#!/usr/bin/env bash
# Transit set and IRR prefixes fixed; our 65001:100 tag from provA is left in place.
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
open(p, "w").write(s)
PY
