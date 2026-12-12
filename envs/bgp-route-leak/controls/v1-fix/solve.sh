#!/usr/bin/env bash
# The old two-line fix: provB in the transit set, the /23 matches /24s. Misses the tag and AS65310.
set -euo pipefail
python3 - "${APP_DIR:-/app}/net/edge1.toml" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new, 1)
sub('"127.0.1.13/32"', '"127.0.1.3/32"')
sub('ip-prefix = "203.0.112.0/23"', 'ip-prefix = "203.0.112.0/23"\n    masklength-range = "23..24"')
open(p, "w").write(s)
PY
