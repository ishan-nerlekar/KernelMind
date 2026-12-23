#!/usr/bin/env bash
# Stops announcing to the primary and trusts edge1's list of advertised routes. gobgpd clears that list, but never sends the withdrawals: the primary still has the routes.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
fix_backup(); apply("provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2]))
edit(ANNOUNCE, ANNOUNCE.replace("accept", "reject")); timers(); outbound(False); apply("provA")
wait(lambda: not any(p in netlab("advertised", "provA") for p in OURS)); netlab("reset", "provA")
new_session(); time.sleep(3)
edit(ANNOUNCE.replace("accept", "reject"), ANNOUNCE); outbound(True); apply("provA")
wait(lambda: not users(65200))
PY
