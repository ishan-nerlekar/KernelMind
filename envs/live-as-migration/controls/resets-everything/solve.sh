#!/usr/bin/env bash
# Resets the provider sessions too, to be sure that they send the new routes on.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT, BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
netlab("reset", "provA"); netlab("reset", "provB")
time.sleep(5); w.settle(); record(w.lost)
PY
