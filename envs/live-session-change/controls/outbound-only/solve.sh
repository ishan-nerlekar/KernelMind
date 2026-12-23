#!/usr/bin/env bash
# Moves only outbound traffic; the internet still reaches us over the session.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); outbound(False); apply(); time.sleep(3); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); apply()
wait(lambda: not users(65200))
PY
