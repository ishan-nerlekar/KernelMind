#!/usr/bin/env bash
# Hidden verifier. Restarts the lab from pristine copies (tests/lab), with only edge1's config taken
# from the agent's workspace. Checks the provA session stays up, routing still follows the contracts,
# and a dead provA (its router frozen, so it stops sending anything) is noticed within the 10 s SLA.
# Reward 1 only if every check passes.
# No pipefail: `rib | grep -q` ends as soon as grep matches, and the SIGPIPE that gives the writer would
# turn a match into a failure.
set -u
APP="${APP_DIR:-/app}"; T="${TESTS_DIR:-/tests}"; LOGS="${LOGS_DIR:-/logs/verifier}"
mkdir -p "$LOGS"
export NETLAB_ROOT="$T/lab" NETLAB_EDGE="$APP/net/edge1.toml" NETLAB_LOG=/tmp/km-verify-lab
pkill -x gobgpd; sleep 1; rm -rf "$NETLAB_LOG"
# The other networks' routers start before ours and are not the agent's work. If one hangs while starting, start the lab
# again; after three tries stop without a reward, which the harness reports as an error, not a fail.
lab() {  # up|deploy, log file
  local tries=1
  bash "$T/lab/netlab" "$1" > "$2" 2>&1
  while grep -qE '^(prov|cust|inet)[A-Za-z]*: ' "$2"; do
    [ $tries -ge 3 ] && { cat "$2"; pkill -9 -x gobgpd; echo "the lab did not start; not graded"; exit 1; }
    tries=$((tries+1)); pkill -9 -x gobgpd
    bash "$T/lab/netlab" restart > "$2" 2>&1
  done
}
lab up "$LOGS/netlab.log"
# Under load (several labs at once) sessions can take longer than netlab's own 30 s wait.
for _ in $(seq 180); do [ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" -ge 2 ] && break; sleep 0.5; done

declare -A PORT=([edge1]=50051 [provA]=50052 [provB]=50053 [inet]=50054)
rib()   { gobgp -p "${PORT[$1]}" global rib -a ipv4 "${@:2}" 2>/dev/null; }
best()  { rib "$1" "$2" | grep -E '^\*>'; }
via()   { best "$1" "$2" | grep -qE "^\*> +${2//./\\.} +[0-9.]+ +$3( |$)"; }
upA()   { gobgp -p 50051 neighbor 2>/dev/null | grep -E "^ *127\.0\.1\.2 " | grep -q Establ; }
flops() { gobgp -p 50051 neighbor 127.0.1.2 2>/dev/null | sed -nE 's/.*Flops = ([0-9]+).*/\1/p'; }
await() { for _ in $(seq 20); do eval "$1" && return 0; sleep 0.5; done; return 1; }
# provA's session stays established, without a single flap, for $1 seconds
steady(){ local f0; upA || return 1; f0=$(flops); for _ in $(seq "$1"); do sleep 1; upA || return 1; done; [ "$(flops)" = "$f0" ]; }

failed=(); total=0
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); fi; }

await upA; await 'via edge1 45.50.39.0/24 65100'
check sessions_up         '[ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" = 2 ]'
check provA_session_steady 'steady 30'
check outbound_via_provA  'via edge1 45.50.0.0/24 65100 && via edge1 45.50.39.0/24 65100'
check inbound_via_provA   'via inet 198.51.100.0/24 65100'

# provA's router hangs: no keepalives, no notification. edge1 must notice within 10 s and fail over.
kill -STOP "$(cat "$NETLAB_LOG/run/provA.pid")"
sleep 11
check dead_provA_detected_within_10s '! upA && via edge1 45.50.0.0/24 65200'
kill -CONT "$(cat "$NETLAB_LOG/run/provA.pid")"

bash "$T/lab/netlab" down >/dev/null 2>&1
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
