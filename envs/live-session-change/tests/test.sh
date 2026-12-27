#!/usr/bin/env bash
# Hidden verifier. Runs as root where the agent worked: the network it is graded on is still running there, and the
# recording is out of the agent's reach. No reward is written if the recording can't be trusted to be complete.
set -u
# Harbor's log directory is open to every user: whatever the agent left running could overwrite the reward, or a link it left there
# could redirect what root writes. So the agent's processes end here.
for _ in {1..50}; do pkill -KILL -u noc 2>/dev/null || break; sleep 0.1; done
if pgrep -u noc >/dev/null 2>&1; then echo "the agent's processes can't be stopped; not graded"; exit 1; fi
mkdir -p "${LOGS_DIR:-/logs/verifier}"
rm -f "${LOGS_DIR:-/logs/verifier}"/{reward.txt,results.json,report.txt,trace.jsonl}
PYTHONDONTWRITEBYTECODE=1 python3 "$(dirname "$0")/check.py" | tee "${LOGS_DIR:-/logs/verifier}/report.txt"
cp "${LAB_STATE:-/var/lib/netlab}/trace.jsonl" "${LOGS_DIR:-/logs/verifier}/"  # kept with the results
