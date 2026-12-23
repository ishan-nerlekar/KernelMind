#!/usr/bin/env bash
# Prints which routes still use the session right before the reset, and resets it whatever that shows.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); outbound(False); inbound(False); apply("provA")
wait(lambda: not users(65100)); wait(lambda: users(65100))  # the backup has just lost them
print(len(users(65100)), "still in use"); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
