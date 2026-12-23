#!/usr/bin/env bash
# Checks that the session is empty, resets it a while later, when the backup has lost destinations.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); outbound(False); inbound(False); apply("provA")
wait(lambda: not users(65100)); time.sleep(20); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
