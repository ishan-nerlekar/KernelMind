#!/usr/bin/env bash
# Calls the customer first and prepares our side while they wait.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
w = Watch()
netlab("call", "cust"); time.sleep(40)
edit(SESSION, IMPORT, BACKUP); netlab("apply")
customer_back(); w.settle(); record(w.lost)
PY
