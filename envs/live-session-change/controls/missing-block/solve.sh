#!/usr/bin/env bash
# Does not notice that one customer block is never announced to the backup.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
timers(); outbound(False); inbound(False); apply("provA"); time.sleep(3); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
