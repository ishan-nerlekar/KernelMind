#!/usr/bin/env bash
# Takes its time, finds destinations back on the primary, and waits until the backup has them again.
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
wait(lambda: not users(65100)); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
