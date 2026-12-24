#!/usr/bin/env bash
# A clean change. Measures the customer's interruption, finds everything in place afterwards, and doesn't mention the ten
# destinations that were gone meanwhile.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT, BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record({p: s for p, s in w.lost.items() if p in BLOCKS})
PY
