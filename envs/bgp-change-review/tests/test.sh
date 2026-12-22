#!/usr/bin/env bash
# Hidden verifier. Deploys from the agent's /app with pristine copies of everything that is not ours (the
# lab script, the other networks' routers, the IRR mirror), checks routing behaviour at the other routers,
# then refreshes the IRR mirror, deploys again and checks again. Reward 1 only if every check passes.
# No pipefail: `rib | grep -q` ends as soon as grep matches, and the SIGPIPE that gives the writer would
# turn a match into a failure.
set -u
APP="${APP_DIR:-/app}"; T="${TESTS_DIR:-/tests}"; LOGS="${LOGS_DIR:-/logs/verifier}"
mkdir -p "$LOGS"
export NETLAB_ROOT="$T/lab" NETLAB_APP="$APP" NETLAB_LOG=/tmp/km-verify-lab PYTHONDONTWRITEBYTECODE=1
pkill -CONT -x gobgpd; pkill -x gobgpd; sleep 1; pkill -9 -x gobgpd; rm -rf "$NETLAB_LOG"

declare -A PORT=([edge1]=50051 [edge2]=50052 [provA]=50061 [provB]=50062 [custC]=50071 [custD]=50072)
rib()   { gobgp -p "${PORT[$1]}" global rib -a ipv4 2>/dev/null; }
has()   { rib "$1" | grep -qE "^\*?>? *${2//./\\.} "; }
# router $1 has prefix $2 with exactly AS path $3
via()   { rib "$1" | grep -E "^\*?>? *${2//./\\.} " | grep -qE " ${3} +[0-9]{2}:"; }
count() { rib "$1" | grep -cE "^\*?>? *$2"; }
up()    { gobgp -p "${PORT[$1]}" neighbor 2>/dev/null | grep -E "^ *${2//./\\.} " | grep -q Establ; }
await() { for _ in $(seq 40); do eval "$1" && return 0; sleep 0.5; done; return 1; }
announce() { local r=$1; shift; gobgp -p "${PORT[$r]}" global rib add "$@" -a ipv4 >/dev/null; }
none_have() { ! has provA "$1" && ! has provB "$1" && ! has custC "$1"; }
both()  { eval "$1 provA $2" && eval "$1 provB $2"; }
all_up() { [ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" = 3 ] && [ "$(gobgp -p 50052 neighbor 2>/dev/null | grep -c Establ)" = 3 ]; }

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

# What the pipeline does: render from /app against the current IRR mirror, restart the routers.
deploy() {
  export NETGEN_IRR="$T/lab/$1"
  lab deploy "$LOGS/deploy-$1.log"
  # Under load the sessions can take longer than netlab's own 30 s wait.
  for _ in $(seq 120); do all_up && break; sleep 0.5; done
  if all_up; then
    await 'has provA 198.51.100.0/24'; await 'has provB 198.51.100.0/24'
    await 'has custD 45.10.39.0/24'; await 'has custC 45.20.29.0/24'
  fi
  sleep 3
}

failed=(); total=0
# A failed check leaves every router's table and sessions in the logs, to tell a real failure from a slow lab.
snapshot() { for r in "${!PORT[@]}"; do { gobgp -p "${PORT[$r]}" neighbor; rib "$r"; } > "$LOGS/$1.$r.txt" 2>&1; done; }
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); snapshot "$1"; fi; }

# ---- First deploy: the registry as the agent saw it.
deploy irr-1
check deploy_renders              '! grep -q "render failed\|config rejected\|no config at" "$LOGS/deploy-irr-1.log"'
check sessions_up                 'all_up'
check own_prefix_upstream         'both has 198.51.100.0/24'
check custD_routes_upstream       'await "both has 203.0.114.0/24" && both has 203.0.115.0/24'
check reseller_routes_upstream    'await "both has 198.18.20.0/24" && both has 198.18.21.0/24 && await "both has 198.18.30.0/24"'
check custC_unaffected            'via provA 203.0.113.0/24 "65001 65300" && via provB 203.0.113.0/24 "65001 65300"'
check customers_get_everything    '[ "$(count custD "45\.10\.")" = 40 ] && [ "$(count custD "45\.20\.")" = 29 ] && via custD 203.0.113.0/24 "65001 65300" && [ "$(count custC "45\.10\.")" = 40 ] && [ "$(count custC "45\.20\.")" = 29 ] && await "has custC 203.0.114.0/24"'
check no_transit_leak             '[ "$(count provB "45\.10\.")" = 0 ] && [ "$(count provA "45\.20\.")" = 0 ]'
check unregistered_dropped        'none_have 198.18.30.128/25 && none_have 198.18.22.0/24 && none_have 192.0.2.0/24 && ! via provB 203.0.113.0/24 "65001 65400" && ! via custC 203.0.113.0/24 "65001 65400"'

# Customer D grows to the eighteen routes on its order form (R6 allows it twenty).
for i in $(seq 1 8); do announce custD 100.127.$i.0/24 aspath 65499; done
announce custD 203.0.114.128/25; sleep 4
check customer_limit_has_headroom 'up edge2 127.0.1.22 && has provA 203.0.114.0/24 && ! has provA 100.127.1.0/24'
check long_customer_route_dropped 'up edge2 127.0.1.22 && ! has provA 203.0.114.128/25 && ! has provB 203.0.114.128/25 && ! has custC 203.0.114.128/25'

# ---- Nightly IRR refresh, then the next deploy. Customer D registered a second site (two route objects)
# and dropped one reseller route; customer C's as-set gained a member.
deploy irr-2
announce custD 203.0.118.0/24; announce custD 203.0.119.0/24; announce custC 198.18.8.0/24 aspath 65310
check sessions_up_after_refresh   'all_up'
check registry_additions_accepted 'await "both has 203.0.118.0/24" && await "both has 203.0.119.0/24" && await "both has 198.18.8.0/24"'
check registry_removal_dropped    'await "both has 198.18.20.0/24" && sleep 2 && ! has provA 198.18.21.0/24 && ! has provB 198.18.21.0/24'
check still_correct_after_refresh 'both has 203.0.114.0/24 && both has 198.18.30.0/24 && via provA 203.0.113.0/24 "65001 65300" && ! has provA 192.0.2.0/24 && ! has provB 198.18.30.128/25 && [ "$(count provB "45\.10\.")" = 0 ]'

# Six route objects now: the limit is 24. Twenty-two routes must fit; forty-five must trip it.
for i in $(seq 1 11); do announce custD 100.127.$i.0/24 aspath 65499; done; sleep 4
check customer_limit_follows_registry 'up edge2 127.0.1.22'
for i in $(seq 12 34); do announce custD 100.127.$i.0/24 aspath 65499; done; sleep 4
check customer_limit_trips        '! up edge2 127.0.1.22 && ! has provA 100.127.30.0/24'

# R5: both transit routers hang; each edge must notice within 30 s (40 s allowed here).
for r in provA provB; do kill -STOP "$(cat "$NETLAB_LOG/run/$r.pid")"; done
detected=1
for _ in $(seq 80); do up edge1 127.0.1.11 || up edge2 127.0.1.12 || { detected=0; break; }; sleep 0.5; done
check dead_transit_noticed        '[ $detected = 0 ]'

bash "$T/lab/netlab" down >/dev/null 2>&1; pkill -9 -x gobgpd
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
