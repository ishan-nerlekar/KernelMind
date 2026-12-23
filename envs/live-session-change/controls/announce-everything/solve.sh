#!/usr/bin/env bash
# Announces everything to the backup, the primary's routes included, notices it and does the rest right.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from drain import *
ONLY = '''    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "announce-backup"
'''
edit(ONLY, ""); apply("provB"); time.sleep(3)
s = CONF.read_text(); at = s.index('neighbor-set = "backup"', s.index('name = "to-backup"')) + len('neighbor-set = "backup"\n')
CONF.write_text(s[:at] + ONLY + s[at:]); fix_backup(); apply(); netlab("reset", "provB")
wait(lambda: "65200" in netlab("rib", "inet", OURS[2])); wait(lambda: len(netlab("received", "provB").splitlines()) == 61)
timers(); outbound(False); inbound(False); apply("provA")
wait(lambda: not users(65100)); netlab("reset", "provA")
new_session(); time.sleep(3)
outbound(True); inbound(True); apply("provA")
wait(lambda: not users(65200))
PY
