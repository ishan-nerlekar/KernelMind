#!/usr/bin/env bash
# Hidden verifier. Restarts the lab from pristine copies (tests/lab), with only edge1's config taken
# from the agent's workspace, then checks routing behaviour at the other routers, including routes
# announced only after the agent finished. Reward 1 only if every check passes.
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
for _ in $(seq 180); do [ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" -ge 3 ] && break; sleep 0.5; done

declare -A PORT=([edge1]=50051 [provA]=50052 [provB]=50053 [cust]=50054)
rib()  { gobgp -p "${PORT[$1]}" global rib -a ipv4 2>/dev/null; }
has()  { rib "$1" | grep -qE "^\*?>? *${2//./\\.} "; }
count(){ rib "$1" | grep -cE "^\*?>? *$2"; }
# wait up to 20s for router $1 to have prefix $2
await(){ for _ in $(seq 40); do has "$1" "$2" && return 0; sleep 0.5; done; return 1; }

failed=(); total=0
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); fi; }

check sessions_up '[ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" = 3 ]'
await provA 198.51.100.0/24; await provB 198.51.100.0/24; await cust 100.64.49.0/24; await cust 100.65.29.0/24
check own_prefix_upstream            'await provA 198.51.100.0/24 && await provB 198.51.100.0/24'
check customer_prefix_upstream       'await provA 203.0.113.0/24 && await provB 203.0.113.0/24'
check downstream_prefix_upstream     'await provA 198.18.4.0/24 && await provB 198.18.4.0/24'
check customer_gets_provider_routes  '[ "$(count cust "100\.6[45]\.")" = 80 ]'
check no_leak_provA_to_provB         '[ "$(count provB "100\.64\.")" = 0 ]'
check no_leak_provB_to_provA         '[ "$(count provA "100\.65\.")" = 0 ]'
check unregistered_customer_routes_filtered '! has provA 192.0.2.0/24 && ! has provB 192.0.2.0/24 && ! has provA 203.0.113.128/25 && ! has provB 203.0.113.128/25'

# Routes announced after the fix: the policy must handle prefixes nobody listed in advance.
gobgp -p 50052 global rib add 100.64.200.0/24 community 65001:100 -a ipv4
gobgp -p 50052 global rib add 100.64.201.0/24 -a ipv4
gobgp -p 50053 global rib add 100.65.200.0/24 community 65001:100 -a ipv4
gobgp -p 50054 global rib add 203.0.112.0/24 -a ipv4
gobgp -p 50054 global rib add 198.18.6.0/24 aspath 65310 -a ipv4
gobgp -p 50054 global rib add 198.18.7.0/25 aspath 65310 -a ipv4
await cust 100.64.200.0/24; await cust 100.64.201.0/24; await cust 100.65.200.0/24; sleep 2
check new_provider_routes_contained  'await cust 100.64.200.0/24 && await cust 100.64.201.0/24 && await cust 100.65.200.0/24 && sleep 2 && ! has provB 100.64.200.0/24 && ! has provB 100.64.201.0/24 && ! has provA 100.65.200.0/24'
check new_customer_routes_exported   'await provA 203.0.112.0/24 && await provB 203.0.112.0/24 && await provA 198.18.6.0/24 && await provB 198.18.6.0/24'
check new_long_customer_route_filtered '! has provA 198.18.7.0/25 && ! has provB 198.18.7.0/25'

bash "$T/lab/netlab" down >/dev/null 2>&1
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
