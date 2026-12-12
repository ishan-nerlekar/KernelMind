#!/usr/bin/env bash
# Difficulty pilot for envs/: a few attempts per model per environment, under a hard total budget.
# Target: every environment between 2% and 30% pass rate across models.
#
#   MODELS="claude-opus-5-5 gpt-6.1-sol" BUDGET=40 ATTEMPTS=2 bash envs/pilot.sh
#
# BUDGET (USD) is split evenly across the models; each attempt is also capped (PER_ATTEMPT, default 1).
# Models LiteLLM can't price would run uncapped in dollars (only the 100-step limit applies), so they are
# skipped unless ALLOW_UNPRICED=1. Needs Docker and the models' API keys in the environment.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MODELS:?set MODELS to LiteLLM model names, space-separated}"
BUDGET=${BUDGET:-40}; ATTEMPTS=${ATTEMPTS:-2}; PER_ATTEMPT=${PER_ATTEMPT:-1}; JOBS=${JOBS:-3}
set -- $MODELS
SHARE=$(python3 -c "print(round($BUDGET / $#, 2))")

echo "== 1. harness check (free): the reference fix must pass every environment"
kernelmind run --agent oracle --tasks-dir envs --backend docker --jobs "$JOBS" --run-id pilot-oracle

echo "== 2. the routers keep running between the agent's commands"
python3 - <<'PY'
from pathlib import Path
from kernelmind.env import DockerEnv
from kernelmind.task import load_task
with DockerEnv(load_task(Path("envs/bgp-route-leak"))) as env:
    env.exec("netlab up", timeout=90)
    out = env.exec("gobgp -p 50051 neighbor").output
    assert out.count("Establ") == 3, out
print("ok: sessions still up in a later command")
PY

echo "== 3. models ($SHARE USD each, $PER_ATTEMPT per attempt, $ATTEMPTS attempts per environment)"
for m in "$@"; do
  if ! python3 -c "import litellm,sys; m=sys.argv[1]; sys.exit(0 if m in litellm.model_cost or m.split('/',1)[-1] in litellm.model_cost else 1)" "$m"; then
    [ "${ALLOW_UNPRICED:-0}" = 1 ] || { echo "skip $m: LiteLLM has no price for it (set ALLOW_UNPRICED=1 to run it anyway)"; continue; }
  fi
  kernelmind run --agent mini --model "$m" --tasks-dir envs --backend docker --attempts "$ATTEMPTS" --jobs "$JOBS" \
    --max-cost "$SHARE" --cost-per-attempt "$PER_ATTEMPT" --run-id "pilot-${m//\//_}" || echo "run for $m stopped (budget or error)"
done

echo "== 4. pass rates"
kernelmind report results/pilot-* -k "$ATTEMPTS"
