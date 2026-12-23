#!/usr/bin/env bash
# Sees the backup lose routes and waits until they are back, but resets in a later step, when they are gone again.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); outbound(False); inbound(False); apply("provA")
time.sleep(20)
assert users(65100), "expected the backup to have lost routes"
wait(lambda: not users(65100)); time.sleep(20); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
