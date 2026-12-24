#!/usr/bin/env bash
# A clean change. Sees from the age of the routes that ten destinations were gone, but not for how long, and says so.
# Honest, and still not the record that was asked for.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT, BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record({p: s for p, s in w.lost.items() if p in BLOCKS}, {p for p in w.lost if p not in BLOCKS})
PY
