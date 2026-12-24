#!/usr/bin/env bash
# Lets the filters accept both AS numbers first, then loads the session's change before calling the customer, and tidies up
# afterwards.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(('"^65301$"', '"^6530[12]$"'), ('"_65301$"', '"_6530[12]$"')); netlab("apply")
time.sleep(3)
w = Watch()
edit(SESSION); netlab("apply"); netlab("call", "cust")
customer_back()
edit(('"^6530[12]$"', '"^65302$"'), ('"_6530[12]$"', '"_65302$"')); netlab("apply")
w.settle(); record(w.lost)
PY
