#!/usr/bin/env bash
# Misses the filter for the backup provider; everything works, until the primary fails.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record(w.lost)
PY
