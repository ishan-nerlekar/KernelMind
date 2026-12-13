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
