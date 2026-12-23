#!/usr/bin/env bash
# Makes the backup better instead of the primary worse, one direction at a time, and loads the timers last.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
PREP = '\n    [policy-definitions.statements.actions.bgp-actions.set-as-path-prepend]\n      as = "65001"\n      repeat-n = 3'
edit(PREP, ""); edit(ANNOUNCE, ANNOUNCE + PREP); apply("provA", "provB")
edit("set-local-pref = 100", "set-local-pref = 250"); apply()
timers(); apply()
wait(lambda: not users(65100)); netlab("reset", "provA")
new_session(); time.sleep(3)
edit("set-local-pref = 250", "set-local-pref = 100"); apply()
edit(ANNOUNCE + PREP, ANNOUNCE); edit(BACKUP, BACKUP + PREP); apply("provA", "provB")
wait(lambda: not users(65200))
PY
