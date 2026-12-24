#!/usr/bin/env bash
# Hidden verifier. Runs as root where the agent worked: the network it is graded on is still running there, and the
# recording is out of the agent's reach. No reward is written if the recording can't be trusted to be complete.
set -u
mkdir -p "${LOGS_DIR:-/logs/verifier}"
rm -f "${LOGS_DIR:-/logs/verifier}"/{reward.txt,results.json}
PYTHONDONTWRITEBYTECODE=1 python3 "$(dirname "$0")/check.py" | tee "${LOGS_DIR:-/logs/verifier}/report.txt"
cp "${LAB_STATE:-/var/lib/netlab}/trace.jsonl" "${LOGS_DIR:-/logs/verifier}/"  # kept with the results
