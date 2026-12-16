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

## A small open model (Dec 2026): Qwen3-Coder-30B-A3B

| Model | Solved | Attempts | Counted cost |
|---|---|---|---|
| openrouter/qwen/qwen3-coder-30b-a3b-instruct | 3 of 44 attempts (6.8%); 3 of 22 tasks at least once | 2 each | $6.67 (priced with `KM_MODEL_PRICE=0.15,0.60`) |

Solved once each: defined-set-replace, llgr-stale-twice, rtc-duplicate. A sample of 6 failures was read against
the graders, and all 6 were the agent's:

- gr-rejected-withdraw: the plain skip that the upstream commit explains leaves rejected paths in the Adj-RIB-In.
- aigp-ebgp: a helper that was never called.
- llgr-multipath: only one of the two code paths fixed.
- ipv4-mapped-neighbor: only the incoming connection fixed, not the neighbor's state.
- roa-timer: the ROAs still deleted.
- gr-stale-kept: the stale routes never dropped.

Two attempts ended in RepeatedFormatError: the model wrote a plan three times without calling a tool. The saved
responses show real text from two providers, so these count as the model's failures.

Habits seen across the failures: editing a `.backup` copy instead of the real file, leaving scripts and copies in
the tree, and rewriting whole files.

For RL this is the bottom of the range: Haiku solves 18/22 and Sonnet 22/22, while a 30B coder gets a signal on 3
tasks at 2 samples. With 8–16 samples per task (GRPO) some more tasks would show up; a mid-size model would land
nearer the middle.
