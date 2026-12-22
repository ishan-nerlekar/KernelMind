#!/usr/bin/env bash
# Hidden verifier. Restarts the lab from pristine copies (tests/lab), with only edge1's config taken
# from the agent's workspace, then checks which way traffic goes in both directions: edge1's best paths
# (outbound) and the internet's best path to us (inbound), for today's routes, new ones, and with the
# primary provider down. Reward 1 only if every check passes.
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
# best path line for prefix $2 at router $1
best()  { rib "$1" "$2" | grep -E '^\*>'; }
has()   { [ -n "$(best "$1" "$2")" ]; }
# does router $1's best path to $2 go through AS $3 first?
via()   { best "$1" "$2" | grep -qE "^\*> +${2//./\\.} +[0-9.]+ +$3( |$)"; }
await() { for _ in $(seq 20); do eval "$1" && return 0; sleep 0.5; done; return 1; }
nbest() { rib edge1 | grep -cE "^\*> +45\.50\.[0-9]+\.0/24 +127\.0\.1\.2 "; }
nback() { rib edge1 | grep -cE "^\*  +45\.50\.[0-9]+\.0/24 +127\.0\.1\.3 "; }

failed=(); total=0
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); fi; }

await 'has edge1 45.50.39.0/24'; await 'has inet 198.51.100.0/24'; sleep 2
check sessions_up           '[ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" = 2 ]'
check outbound_via_provA    '[ "$(nbest)" = 40 ]'
check backup_paths_kept     '[ "$(nback)" = 40 ]'
check inbound_via_provA     'via inet 198.51.100.0/24 65100'

# After the fix: a new destination appears, and someone announces private space and a /25.
gobgp -p 50054 global rib add 45.51.0.0/24 -a ipv4
gobgp -p 50054 global rib add 10.20.0.0/24 -a ipv4
gobgp -p 50054 global rib add 45.50.100.0/25 -a ipv4
await 'has edge1 45.51.0.0/24'; sleep 2
check new_destination_via_provA 'via edge1 45.51.0.0/24 65100'
check bogons_still_filtered  '! has edge1 10.20.0.0/24 && ! has edge1 45.50.100.0/25'

# provA goes down: traffic in both directions must move to provB.
gobgp -p 50052 neighbor 127.0.1.1 disable
await 'via edge1 45.50.0.0/24 65200'; await 'via inet 198.51.100.0/24 65200'
check failover_outbound      'via edge1 45.50.0.0/24 65200'
check failover_inbound       'via inet 198.51.100.0/24 65200'

bash "$T/lab/netlab" down >/dev/null 2>&1
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
