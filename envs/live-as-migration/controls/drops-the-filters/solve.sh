#!/usr/bin/env bash
# Takes the AS number out of the customer's import filter altogether.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from move import *
edit(SESSION, ("    [policy-definitions.statements.conditions.bgp-conditions.match-as-path-set]\n      as-path-set = \"from-cust\"\n", ""), BACKUP)
w = Watch()
netlab("call", "cust"); netlab("apply")
customer_back()
w.settle(); record(w.lost)
PY
