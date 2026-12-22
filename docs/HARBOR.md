# KernelMind Networking

54 network debugging tasks for agents, each with a grader that has been checked in both directions.

```sh
harbor run -d kernelmind/networking -a <agent> -m <model>
```

| Kind | Tasks | The agent gets | Graded on |
|---|---|---|---|
| `bgp-*` | 6 | A broken lab of BGP routers and an incident ticket | How the routers behave afterwards, including routes announced only after the agent has finished |
| `coredns-*` | 26 | [CoreDNS](https://github.com/coredns/coredns)'s source just before a real bug fix (July to November 2026) and a report of the symptom | The tests that came with the fix, the package's other tests, a full build, and in 12 of the 48 source tasks a test we added |
| `gobgp-*` | 21 | The same for [GoBGP](https://github.com/osrg/gobgp) | The same |
| `netlink-*` | 1 | The same for [netlink](https://github.com/vishvananda/netlink), a Go library | The same |

## Checked in both directions

Tests can be wrong in two ways: rejecting a correct fix, or accepting a wrong one. A task is included only if:

- the starting state fails, on the checks named for it;
- the reference fix passes, and so does at least one correct fix written differently;
- at least three plausible wrong fixes fail, each on the check aimed at it.

That is 403 cases over the 54 tasks, all run through Harbor before release
([how](https://github.com/ishan-nerlekar/KernelMind/blob/main/tools/harbor_release.py)). The wrong fixes are in the
[repository](https://github.com/ishan-nerlekar/KernelMind), not in this dataset.

It matters because projects' own tests miss things. When gpt-oss-120b was run on a larger set of these tasks, 19 fixes passed the
tests that came with the real fix and
[8 of them were wrong](https://thegradersaidyes.hashnode.dev/19-fixes-passed-the-tests-11-were-right).

## How grading works

- **Only changes to `/app` count.** They are applied to a clean copy of the image in a separate container, and the tests
  run there. A replaced toolchain or a process left running has no effect.
- **No internet while the agent works.** The source tasks' fixes are public, so an agent with internet access could download the answer.
  Harbor allows only the model's own API. This needs an environment that can change its network policy after start;
  Harbor stops with an error where it can't.
- **A missing result is an error, not a fail.** That includes a lab in which another network's router, not the agent's, will not
  start after three tries.

Needs a Harbor version with separate verifiers and network policies; checked with 0.31.

## What to expect

| Model | GoBGP (21 tasks) | CoreDNS and netlink (27 tasks) |
|---|---|---|
| gpt-oss-120b | 1, one attempt each | 8, one attempt each |
| Qwen3-Coder-30B | 3 at least once in two attempts | not run |
| Claude Haiku 5.5 | 16, one attempt each, or two where the task was corrected | 48 of 52 attempts, 25 tasks at least once |
| Claude Sonnet 5.5 | the 5 Haiku missed; not run on the others | not run |

Two more Haiku attempts on the CoreDNS tasks are left out, because our report was unclear when they ran.

On the labs, Haiku 5.5 passed 34 of 37 attempts, Sonnet 5.5 27 of 27 and Opus 5.5 14 of 14, some of them on earlier versions
of the labs. These numbers come from KernelMind's own harness with mini-swe-agent, not from Harbor.
Two more Haiku lab attempts were first recorded as fails because the verifier had trouble; both configurations passed when
graded again, and they count as passes here.

**This does not separate frontier models.** It is meant for training and evaluating small and mid-size models, and as an
example of a checked grader.

## Known limits

- Code under test runs in the same process as the tests, so a fix could print a fake PASS line. It would be plain in
  `verifier/agent.diff`.
- The source tasks' fixes are public and may be in the training data of models trained after mid-2026.
- The labs check timing (sessions, failover). On an overloaded machine, run fewer at once with `-n`.

Apache-2.0. CoreDNS, GoBGP and netlink are also Apache-2.0; their source is included in their tasks with their licences.
