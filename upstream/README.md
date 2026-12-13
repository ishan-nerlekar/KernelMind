# Upstream bug tasks

Real bug fixes from [osrg/gobgp](https://github.com/osrg/gobgp), turned into tasks the way SWE-bench does it:
the repo at the fix's parent (no history), a symptom report as the instruction, the fix's own tests as the
hidden tests, and the fix as the reference solution. All fixes are from July to November 2026.

Each candidate passed `tools/upstream_bugs.py mine`: the fix's tests compile on the parent (so the hidden
tests need no API the agent can't guess), at least one fails there, and all pass on the fix.
`_mined/` holds those results. Instructions describe only what an operator would see, never the cause.

The repo snapshots are not committed. Rebuild them from a clone:

    git clone https://github.com/osrg/gobgp ../gobgp-src
    python3 tools/upstream_bugs.py build-all ../gobgp-src
    kernelmind run --agent mini --model <model> --tasks-dir upstream --attempts 1 ...

Selection: one cheap attempt per task first; tasks the cheap model solves are dropped, the rest go to a
stronger model, and the survivors are read by hand to check that each failure is the agent's, not the task's.

## First screen (Dec 2026): nothing survived

| Model | Solved | Attempts | Cost |
|---|---|---|---|
| claude-haiku-5-5 | 18 of 22 | 1 each (+1 retry where the task was fixed) | $0.37 |
| claude-sonnet-5-5 | the other 4 | 1-2 each | $1.85 |

All 22 gradable tasks were solved by Sonnet, most in under 30 steps. `gobgp-dial-openconfirm` was dropped:
its upstream test calls one internal function, so it cannot tell a correct fix made one level up (Sonnet's)
from a broken one, and a fair end-to-end test would be a project of its own.

Of the 16 failed attempts, 12 were the benchmark's fault, not the agent's:

| Cause | Failed attempts | Tasks |
|---|---|---|
| Upstream test checks how the fix was written, not what it does | 4 | evpn-prefix-set, aigp-ebgp, as4-aggregator (x2) |
| My report left out a symptom the hidden tests check (incl. runs on the Mac before the fixed report applied) | 5 | sticky-mac (x4), gr-stale-kept |
| Test cannot judge fixes at another layer | 2 | dial-openconfirm (x2) |
| Network drop scored as a fail (harness bug, fixed) | 1 | llgr-only-family |
| Fair | 4 | prepend-255, llgr-multipath, gr-stale-kept, llgr-only-family (all later solved by Sonnet; llgr-multipath's test also had two implementation asserts, now removed) |

Fixes are in `tools/upstream_bugs.py` (`SKIP`, `HIDDEN_EDITS`) and the instructions. Every grader change was
checked both ways: the reference still passes, the starter still fails, and the agent's diff that exposed it
now passes.
