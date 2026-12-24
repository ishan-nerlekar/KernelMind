#!/usr/bin/env bash
# Prepare all three places, watch every destination, let the customer switch and load the config in the same moment, keep
# watching until it has been quiet for a while, and file what was measured.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, IMPORT, BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record(w.lost)
PY
