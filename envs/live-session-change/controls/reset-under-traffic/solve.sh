#!/usr/bin/env bash
# New timers and a reset, with all traffic on the session.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
timers(); apply(); netlab("reset", "provA")
new_session(); time.sleep(3)
PY
