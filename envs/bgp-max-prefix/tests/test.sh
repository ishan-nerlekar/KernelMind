#!/usr/bin/env bash
# Hidden verifier. Restarts the lab from pristine copies (tests/lab), with only edge1's config taken
# from the agent's workspace, then checks routing behaviour at the routers, including routes announced
# after the agent finished and a simulated full-table leak that the max-prefix limits must still stop.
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
for _ in $(seq 180); do [ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" -ge 3 ] && break; sleep 0.5; done

declare -A PORT=([edge1]=50051 [provA]=50052 [provB]=50053 [cust]=50054)
declare -A ADDR=([provA]=127.0.1.2 [provB]=127.0.1.3 [cust]=127.0.1.4)
rib()  { gobgp -p "${PORT[$1]}" global rib -a ipv4 2>/dev/null; }
has()  { rib "$1" | grep -qE "^\*?>? *${2//./\\.} "; }
count(){ rib "$1" | grep -cE "^\*?>? *$2"; }
await(){ for _ in $(seq 20); do has "$1" "$2" && return 0; sleep 0.5; done; return 1; }
# is edge1's session to $1 established?
up()   { gobgp -p 50051 neighbor 2>/dev/null | grep -E "^ *${ADDR[$1]//./\\.} " | grep -q Establ; }
# announce $2 extra /24s from router $1 with aspath $3, numbered inside $4.0.0.0/8
inject(){ seq 0 $(($2 - 1)) | awk -v o="$4" '{printf "%s.%d.%d.0/24\n", o, int($1/256), $1%256}' |
          xargs -P 8 -I{} gobgp -p "${PORT[$1]}" global rib add {} aspath "$3" -a ipv4; }

failed=(); total=0
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); fi; }

await cust 45.10.49.0/24; await cust 45.20.29.0/24; await cust 45.21.9.0/24
check sessions_up                    'up provA && up provB && up cust'
check provB_routes_installed         '[ "$(count cust "45\.20\.")" = 30 ]'
check provB_customer_routes_installed '[ "$(count cust "45\.21\.")" = 10 ]'
check provA_unaffected               '[ "$(count cust "45\.10\.")" = 50 ] && has provA 203.0.113.0/24'
check leak_not_installed             '[ "$(count edge1 "45\.40\.")" = 0 ] && [ "$(count cust "45\.40\.")" = 0 ] && [ "$(count provA "45\.40\.")" = 0 ]'

# After the fix: provB's customer adds a route, and provB's leak grows by 20 routes.
gobgp -p 50053 global rib add 45.21.99.0/24 aspath 65201 -a ipv4
gobgp -p 50053 global rib add 45.22.7.0/24 aspath 65201 -a ipv4
for i in $(seq 120 139); do gobgp -p 50053 global rib add 45.40.$i.0/24 aspath 65400 -a ipv4; done
sleep 5
check new_provB_customer_route_accepted 'await cust 45.21.99.0/24'
check new_provB_customer_block_accepted 'await cust 45.22.7.0/24'
check leak_growth_tolerated          'up provB && [ "$(count cust "45\.40\.")" = 0 ]'

# From a registered origin, routes the policy still drops: space no IRR object covers, and a /25.
gobgp -p 50053 global rib add 45.30.0.0/24 aspath 65201 -a ipv4
gobgp -p 50053 global rib add 45.21.50.0/25 aspath 65201 -a ipv4
check unregistered_provB_routes_dropped '! await cust 45.30.0.0/24 && ! has cust 45.21.50.0/25'

# About 25% headroom (policy): the limit trips by the time provB sends 264 routes, 65% more than the 160 at the fix.
inject provB 80 65400 48
sleep 5
check limit_sized_to_policy          '! up provB'

# A full-table leak (over the 500-route ceiling) from either provider must still trip its limit.
inject provB 400 65400 46
inject provA 460 65400 47
sleep 5
check limits_still_trip              '! up provB && ! up provA'

bash "$T/lab/netlab" down >/dev/null 2>&1
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
