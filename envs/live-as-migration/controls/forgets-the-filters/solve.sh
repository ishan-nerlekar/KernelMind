#!/usr/bin/env bash
# Changes only the session. It comes up and every route of the customer is rejected.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION)
w = Watch()
netlab("call", "cust"); netlab("apply")
time.sleep(60); w.on = False; w.join(); record(w.lost)
PY
