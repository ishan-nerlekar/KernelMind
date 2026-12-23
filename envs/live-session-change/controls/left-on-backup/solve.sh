#!/usr/bin/env bash
# Leaves the traffic on the backup, which bills per GB.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); outbound(False); inbound(False); apply("provA")
wait(lambda: not users(65100)); netlab("reset", "provA"); new_session()
PY
