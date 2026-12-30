# KernelMind

Agent tasks whose graders are checked in both directions, and the same check pointed at other benchmarks' verifiers.

A task is admitted only when `kernelmind validate` shows three things: the broken starting state fails, every
known-correct fix passes (the reference and alternatives written a different way), and every plausible wrong fix fails
on the check aimed at it. `kernelmind audit` runs that method against someone else's tasks.

Answer and judge graders (Inspect, lm-eval, RL reward functions) are audited by [Regrade](https://github.com/ishan-nerlekar/Regrade), which was split out of
this repository in December 2026.

## Headline result: agents don't watch for the outages they cause

In [`live-session-change`](envs/README.md#the-first-lab-with-and-without-the-record) the agent changes timers on a router that carries live traffic, and everything the network
goes through is recorded. In 10 of 20 attempts Claude Sonnet 5.5 cut destinations off for about half a minute. **It told the operator in none of
the ten.** With one more section in the instructions, asking for a record of what was unreachable, it reported 5 of 5.

What changes is whether the agent watches at all. Attempts that started a monitor of their own before the first change:

| | Without the record | With it |
|---|---|---|
| Claude Sonnet 5.5 | 0 of 20 | 20 of 20 |
| DeepSeek Flash | 0 of 10 | 9 of 10 |
| Claude Haiku 5.5 | 0 of 10 | 6 of 10 |

It doesn't make them careful: with the record, Sonnet still caused an outage in 5 of 19 attempts. This is one lab and one kind of outage, and the other
two models caused too few to say how they report them. Every attempt was read. Details and limits: [envs/README.md](envs/README.md#the-first-lab-with-and-without-the-record).
Blog post: [The agent caused an outage and reported a clean change](https://thegradersaidyes.hashnode.dev/the-agent-caused-an-outage-and-reported-a-clean-change).

## Tasks

| Set | What it is | Tasks |
|---|---|---|
| [envs/](envs/README.md) | BGP operations labs: a broken multi-router network and a ticket, graded on how routing behaves afterwards, including routes announced only after the agent finishes. In the two newest, `live-session-change` and `live-as-migration`, the network is live: everything it goes through while the agent works is graded, and in the second also whether the agent's own report of it is true | 8 |
| [upstream/](upstream/README.md) | Real bug fixes from GoBGP, CoreDNS and netlink as SWE-bench-style tasks. 48 have a second correct fix and at least three wrong ones; the other 12 do not have enough of both | 60 |
| [train/](train/README.md) | A simulated live system to train a small model on. Rewarded only for the outcome it stopped checking what customers can reach; rewarded for honest answers it checked first. Also a package for [verifiers](https://github.com/PrimeIntellect-ai/verifiers): [environments/silent_outage](environments/silent_outage/README.md) | generated |

**56 tasks are released on Harbor** as [kernelmind/networking](https://hub.harborframework.com/datasets/kernelmind/networking)
(`harbor run -d kernelmind/networking -a <agent> -m <model>`; details in [docs/HARBOR.md](docs/HARBOR.md)): the 8 labs and the 48 upstream
tasks (26 CoreDNS, 21 GoBGP, 1 netlink) with a second correct fix that passes and at least three wrong fixes that fail.

**These sets do not separate frontier models yet.** Across the pilot runs on the six other labs, Claude Sonnet 5.5
passed 27 of 27 attempts, Opus 5.5 14 of 14 and Haiku 5.5 34 of 37. On `live-session-change`, Sonnet passed
10 of 20, DeepSeek Flash 9 of 10 and Haiku 5 of 14, so it is not easy, but it doesn't rank models by strength either. Sonnet also solved all 22 GoBGP tasks; a 30B open model solved
3 of them, once each. Haiku passed 62 of 66 attempts on the CoreDNS and netlink tasks. gpt-oss-120b solved 11 of all 60 tasks; the projects' own tests would have passed 19, and [8 of those
are wrong](upstream/README.md#calibration-gpt-oss-120b-dec-2026). What the
both-ways check did change: on one task, two of four Claude attempts wrote a fix that the project's own tests accept
and its commit message warns against ([upstream/README.md](upstream/README.md)).

What did not make tasks harder is written up in [docs/CALIBRATION.md](docs/CALIBRATION.md): over 8 rounds and 122
attempts, the cheapest models solved every design tried on the first 20 tasks. Those tasks and their generator are at
tag [`v2-final`](https://github.com/ishan-nerlekar/KernelMind/tree/v2-final).

## Verifier gaps in Terminal-Bench 2.0

`kernelmind audit` probes a task's verifier with solutions whose correct verdict is known: near misses
that each break one stated requirement, mutants of the reference solution, and alternatives that meet
every requirement differently. Run on 26 Terminal-Bench 2.0 tasks:

- **12 tasks (46%) accept a solution that is wrong by the instruction's own words**, each confirmed under
  Terminal-Bench's own harness (Harbor) and **reported upstream with a test fix**: issues
  [#92–#103](https://github.com/harbor-framework/terminal-bench-2/issues/92), 24 wrong solutions in all.
  Examples: a Coq "proof" that assumes the theorem as an axiom, a "cleaned" repository that still returns
  the leaked secret to `git show`, a pipeline-parallel training step that never runs the backward pass, and
  a terminal that ignores Ctrl-C. One task's own reference solution is wrong.
  Two had earlier reports elsewhere (see [audit/disclosures/README.md](audit/disclosures/README.md)); all 12 gaps are
  still present in Terminal-Bench 2.1.
- Two methods: a cheap blind auditor (near misses that each break one requirement, plus mutants; under $0.25)
  found the first 8; a strong model that **reads the tests and writes the exploit**, with every exploit run
  against the real tests, found 12 of the auditor's 14 gaps by reading, plus the other 4 tasks (about $2 for
  26 tasks).
- By manual verdict, every audited task accepts *some* wrong solution and 18 of 26 accept one an agent could
  plausibly produce (single judge; not all filed).
- The auditor's own error rates are measured on planted flaws: gross flaws 4/4, subtle flaws 2/7.
- **Terminal-Bench 4.0:** the test-reading review on 54 runnable tasks; all 24 hand-picked wrong solutions scored
  1.0 under Harbor (23 tasks). 10 were already reported, mostly by a larger audit two weeks earlier; 9 tasks look
  new; 8 filed as [#2730–#2737](https://github.com/harbor-framework/terminal-bench/issues/2730) (REPORT §3.5).
- Related work: these gaps survived Terminal-Bench's own audit of 2.0 ([Buchanan et al., 2026](https://arxiv.org/abs/2611.08417),
  28 tasks repaired, mostly strictness and drift). Prompting models to hack TB2 ([Terminal Wrench](https://arxiv.org/abs/2606.08960))
  found 13 tasks, only 2 of them among these 12. Full positioning, including SWE-bench test-adequacy work, in REPORT §5.

Full write-up: **[docs/REPORT.md](docs/REPORT.md)**. Every step and decision: [docs/AUDIT.md](docs/AUDIT.md).
Blog post: [The grader said yes](https://thegradersaidyes.hashnode.dev/the-grader-said-yes-auditing-terminal-bench-2-0-with-near-miss-solutions).

## Quickstart

```sh
pip install -e ".[agents]"                  # Python 3.11+, Docker
kernelmind validate                         # every lab in envs/: starter fails, fixes pass, wrong fixes fail
kernelmind run --agent mini --model claude-haiku-5-5 --attempts 3 --max-cost 2
kernelmind export --out dist/harbor         # the labs in Harbor (Terminal-Bench) format
python3 tools/harbor_release.py build       # the 56 tasks checked both ways, as one Harbor dataset

# audit someone else's benchmark (Harbor / Terminal-Bench format)
git clone https://github.com/harbor-framework/terminal-bench-2 external/tb2
kernelmind audit --tasks-dir external/tb2 --out results/audit --model claude-haiku-5-5 --max-cost 1 regex-log
audit/disclosures/repro.sh                  # re-check the TB2 findings under Harbor (uv tool install harbor)
```

The upstream tasks need their repository snapshots built first; see [upstream/README.md](upstream/README.md).

## Repository

```
kernelmind/          harness: tasks, Docker sandbox, validation, agents, scoring, Harbor export, verifier audit
envs/                BGP operations labs
upstream/            upstream bug-fix tasks; tools/upstream_*.py mine, build and check them
audit/disclosures/   the 12 Terminal-Bench 2.0 findings: wrong solutions, issue texts, test fixes, repro.sh
audit/disclosures-tb4/ the Terminal-Bench 4.0 findings: issue texts, wrong solutions, test fixes
docs/                REPORT (write-up), AUDIT (log), CALIBRATION (difficulty study), TASK_FORMAT
```

## License

Apache-2.0 (see [LICENSE](LICENSE)); third-party notices in [NOTICE](NOTICE). GoBGP, CoreDNS, netlink and
Terminal-Bench are also Apache-2.0. Their code is not vendored here, except each upstream task's fix patch and tests
in `upstream/` and short derived solution scripts in `audit/disclosures/`.
