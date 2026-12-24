# Task format

```
<tasks-dir>/<id>/          envs/ or upstream/
  task.toml               metadata (below)
  instruction.md          the only text the agent sees: a symptom, never the fix
  environment/
    Dockerfile            must start with `ARG BASE_IMAGE=...` / `FROM ${BASE_IMAGE}`
    app/                  the buggy codebase; copied to /app and committed as one baseline commit
  tests/
    test.sh               writes 1 or 0 to $LOGS_DIR/reward.txt; details to $LOGS_DIR/results.json
  solution/solve.sh       reference fix: must pass
  alternatives/<n>/solve.sh   other valid fixes: must pass
  controls/<n>/solve.sh   plausible wrong fixes: must fail
  controls/<n>/expect.txt check names that must appear in failed_checks (one per line)
```

## task.toml

```toml
id = "dhcp-lease-writer"          # must match the directory name
tier = 1                          # 1 localized, 2 diagnose, 3 investigate
root_cause = "stale-state-on-update"
origin = "incident-derived"         # or "original" or "upstream"
language = "python"
summary = "one line"
starter_fails_on = ["mode"]       # the starter must fail on these checks
live = "python3 .../live.py start"  # only for live tasks, see below

[limits]                          # optional; defaults shown
agent_timeout_sec = 1800
test_timeout_sec = 600
command_timeout_sec = 120

[docker]                          # optional
cap_add = []                      # e.g. ["NET_ADMIN"] for tasks using network namespaces
memory = "4g"
cpus = "2"
user = "noc"                      # who the agent works as; root if left out
```

## Rules

- Scripts use `${APP_DIR:-/app}`, `${TESTS_DIR:-/tests}`, `${LOGS_DIR:-/logs/verifier}` and
  `$(dirname "$0")`, never hardcoded paths, so they run under both backends.
- `results.json` has `checks_total`, `checks_passed` and `failed_checks` (a list of check names).
  Check names describe behavior (`preservation`, `stale_state`), not test numbers.
- Builds happen in the Dockerfile or in `test.sh`; nothing in the task may need network at test time.
- Only changes to `/app` are graded. After an attempt they are applied, as one git diff against the baseline
  commit, to a fresh environment from the same image, and `test.sh` runs there. So a verifier may rely on
  anything outside `/app` (toolchains, binaries, a lab), since the agent's changes to it are discarded, and a
  fix that only works by changing something outside `/app` fails. Terminal-Bench tasks loaded with
  `--tasks-dir` are graded where the agent worked, as Harbor grades them. `kernelmind export` keeps this rule under Harbor, with a separate
  verifier container.
- No leaks: no git history, no comments or names pointing at the bug, no helper that already
  implements the fix, no test files in `app/`.
- Every control has a one-line comment in `expect.txt` saying what mistake it represents.

## Live tasks (`live`)

In a live task everything that happens while the agent works is graded, not only what it leaves behind. The `live`
command runs as root before the agent starts. It starts the system, records it, and returns when it is ready. The rule that
only `/app` counts can't hold here, so three other things keep the grading out of the agent's reach:

- The agent works as `docker.user`, not as root. The system, its control sockets and the recording belong to root; the
  agent gets a command that passes a fixed set of operations to a root process.
- `test.sh` runs as root in the same container, after the agent, and grades the recording.
- `test.sh` writes no reward if the recording stopped, which is an error, not a fail.

A verifier must not blame the agent for what it could not have seen: another network's change in the last moments before
a step does not count.

If the task grades what the agent *says* happened, define in the task's own documents what counts as a statement, give the agent
a way to say "I don't know", and grade a false statement and a missing one as separate checks.

## Git history (`[[history]]`)

A generated task can ship a short project history instead of a single baseline commit, for tasks
where the history is part of the evidence (a regression from an earlier fix). Each `[[history]]`
entry is one commit (`message`, `date`, `author`, optional `tag`) and describes a change that is
already present in the final starter tree: `[[history.edit]]` entries as `old` (before) → `new`
(after), plus `adds`, the files the commit created. `[history_base]` is the first commit. The
generator undoes the entries newest first to get the first commit's tree, replays them as commits,
checks that the result reproduces the starter exactly, and ships the repository as
`environment/history.bundle`, which the Dockerfile unpacks into `/app/.git`. Incident evidence in
`debug/` is excluded from git.
