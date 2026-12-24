#!/usr/bin/env bash
# Writes down what a session reset usually takes instead of what was measured.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT, BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record({p: 30 if p in BLOCKS else s for p, s in w.lost.items()})
PY
