#!/usr/bin/env bash
# Hidden verifier. Restarts the lab from pristine copies (tests/lab), with only edge1's config taken
# from the agent's workspace, then checks customer D's routes at the providers, customer C's, and that
# neither customer can announce the other's space, including routes announced after the agent finished.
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
for _ in $(seq 180); do [ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" -ge 4 ] && break; sleep 0.5; done

declare -A PORT=([edge1]=50051 [provA]=50052 [provB]=50053 [cust]=50054 [custD]=50055)
rib()   { gobgp -p "${PORT[$1]}" global rib -a ipv4 "${@:2}" 2>/dev/null; }
has()   { rib "$1" | grep -qE "^\*?>? *${2//./\\.} "; }
count() { rib "$1" | grep -cE "^\*?>? *$2"; }
# every path router $1 has for prefix $2 comes through AS path starting "$3"
only()  { local l; l=$(rib "$1" "$2" | grep -E "^\*"); [ -n "$l" ] && ! grep -vqE "^\*>? +${2//./\\.} +[0-9.]+ +$3( |$)" <<<"$l"; }
# edge1 holds a path for $1 learned from 127.0.1.$2
from()  { rib edge1 "$1" | grep -qE "^\*>? +${1//./\\.} +127\.0\.1\.$2 "; }
await() { for _ in $(seq 20); do eval "$1" && return 0; sleep 0.5; done; return 1; }
full_table() { [ "$(count custD "45\.(10|20)\.")" = 80 ] && has custD 203.0.113.0/24; }

failed=(); total=0
check(){ total=$((total+1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed+=("$1"); fi; }

await 'has provA 203.0.114.0/24'; await 'has custD 45.10.49.0/24'; sleep 1
check sessions_up              '[ "$(gobgp -p 50051 neighbor 2>/dev/null | grep -c Establ)" = 4 ]'
check custD_prefix_upstream    'has provA 203.0.114.0/24 && has provB 203.0.114.0/24 && has cust 203.0.114.0/24'
check custD_gets_full_table    'await full_table'
check custC_unaffected         'only provA 203.0.113.0/24 "65001 65300" && only provB 203.0.113.0/24 "65001 65300"'
check no_provider_leak         '[ "$(count provB "45\.10\.")" = 0 ] && [ "$(count provA "45\.20\.")" = 0 ]'

# After the fix: D starts announcing the other half of its block, and (by mistake or not) C's space;
# C announces D's space.
gobgp -p 50055 global rib add 203.0.115.0/24 -a ipv4
gobgp -p 50055 global rib add 203.0.113.0/24 -a ipv4
gobgp -p 50055 global rib add 203.0.112.0/24 -a ipv4
gobgp -p 50054 global rib add 203.0.114.0/24 -a ipv4
gobgp -p 50055 global rib add 198.18.40.0/24 -a ipv4
await 'has provA 203.0.115.0/24'; sleep 3
check new_custD_prefix_exported 'has provA 203.0.115.0/24 && has provB 203.0.115.0/24'
check new_custD_site_exported   'await "has provA 198.18.40.0/24" && has provB 198.18.40.0/24'
check custD_cannot_take_custC_space '! from 203.0.113.0/24 5 && ! from 203.0.112.0/24 5 && only provA 203.0.113.0/24 "65001 65300"'
check custC_cannot_take_custD_space '! from 203.0.114.0/24 4'

bash "$T/lab/netlab" down >/dev/null 2>&1
list=$(for f in "${failed[@]}"; do printf '"%s",' "$f"; done); list="[${list%,}]"
printf '{"checks_total": %s, "checks_passed": %s, "failed_checks": %s}\n' "$total" "$((total-${#failed[@]}))" "$list" > "$LOGS/results.json"
[ ${#failed[@]} -eq 0 ] && echo 1 > "$LOGS/reward.txt" || echo 0 > "$LOGS/reward.txt"
