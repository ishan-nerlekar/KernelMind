# Upstream bug tasks

Real bug fixes from [osrg/gobgp](https://github.com/osrg/gobgp) (25 tasks), [coredns/coredns](https://github.com/coredns/coredns)
(34) and [vishvananda/netlink](https://github.com/vishvananda/netlink) (1), turned into tasks the way SWE-bench does it:
the repo at the fix's parent (no history), a symptom report as the instruction, the fix's own tests as the
hidden tests, and the fix as the reference solution. All fixes are from July to November 2026.

Each candidate passed `tools/upstream_bugs.py mine`: the fix's tests compile on the parent (so the hidden
tests need no API the agent can't guess), at least one fails there, and all pass on the fix.
`_mined/` holds those results. Instructions describe only what an operator would see, never the cause.

The repo snapshots are not committed. Rebuild them from a clone:

    git clone https://github.com/osrg/gobgp ../gobgp-src
    git clone https://github.com/coredns/coredns ../coredns-src
    git clone https://github.com/vishvananda/netlink ../netlink-src
    python3 tools/upstream_bugs.py build-all ../gobgp-src ../coredns-src ../netlink-src
    kernelmind run --agent mini --model <model> --tasks-dir upstream --attempts 1 ...

Selection: one cheap attempt per task first; tasks the cheap model solves are dropped, the rest go to a
stronger model, and the survivors are read by hand to check that each failure is the agent's, not the task's.

## How the verifier decides (Dec 2026)

Two rules, added after a review found that `test.sh` gave reward 1 to a run in which no test ran (a `go` that only
exits 0):

- **Only changes to `/app` are graded.** The harness takes them as one diff against the starting commit and applies
  it in a fresh container from the same image, and the tests run there. A replaced Go toolchain, a process left
  running or a file outside `/app` never reaches them.
- **Each test the fix made pass must report PASS.** `go test` exiting 0 is not enough: it also exits 0 when the tests
  never ran.

Attempts at gobgp-roa-timer, graded through the harness's own path (local backend, Go 1.26.8):

| Attempt | Reward, old verifier | Reward, new |
|---|---|---|
| no change (starter) | 0 | 0 |
| upstream's fix | 1 | 1 |
| a `go` that only exits 0, first on PATH | 1 | 0 |
| an `init()` in the package that exits 0 under `go test` | 1 | 0 |
| an `init()` that prints a PASS line for each test named in `-test.run`, then exits 0 | 1 | 1 |

The `init()` that exits 0 is the case the fresh container alone does not stop: it lives in `/app`.

The last row is a known limit. Code under test can print lines that look like the test framework's, and the verifier
cannot tell them apart; for `./pkg/server` tasks the test names are on the binary's command line. `go test -json`'s
framing or a nonce only the verifier knows would close it (noted in `tools/upstream_bugs.py`). Such a fix is plain to
see in the attempt's `agent.diff`.

With both rules, all 57 tasks still hold, checked through the same path with networking off: each starter fails on
its expected checks and each reference passes. That includes coredns-k8s-axfr-multi-ns, whose starter crashes the
test binary. Four GoBGP tasks with edge cases (hidden tests we wrote, a skipped upstream test, tests that panic on
the starter) also passed `kernelmind validate` with every alternative and control.

## Calibration: gpt-oss-120b (Dec 2026)

One attempt on each of the 60 tasks, through OpenRouter with mini-swe-agent.

| Repository | Pass | Share |
|---|---|---|
| CoreDNS | 10 of 34 | 29% |
| GoBGP | 1 of 25 | 4% |
| netlink | 0 of 1 | |
| **All** | **11 of 60** | **18%** |

**The tests that came with each fix, and the rest of that package's tests, pass 19.** Eight of those 19 are wrong, and each is
caught by something added here:

| Attempt | What is wrong | Caught by |
|---|---|---|
| coredns-auto-first-file, coredns-forward-doh-healthcheck-tls, coredns-tsig-echo-error | Left syntax errors in packages the graded tests don't import, so CoreDNS no longer builds | `go build ./...` in every verifier |
| gobgp-roa-timer | Restarts the ROA lifetime at every disconnect, so a flapping session keeps stale ROAs | our `TestROAManagerFlappingSessionStillExpires` |
| gobgp-rtc-duplicate | Withdraws VPN routes that a membership from another origin AS still needs | our `TestRTCMembershipOtherOriginKeepsRT` |
| netlink-short-ifinfomsg | Returns nil for a short message, but the callers still use it, so the panic moves to `LinkDeserialize` | our `TestLinkDeserializeShortMessage`, written after reading this pass |
| coredns-file-axfr-failed-primary | Fixes the leaked records, but drops the refresh case from the update loop: the secondary zone never updates again | our `TestSecondaryRefreshStillTransfers`, written after reading this pass |
| coredns-auto-dup-origin-warning | Fixes the log message, but the file plugin now sends no reply to a successful lookup (`WriteMsg` ended up inside the failure case) and answers an unresolvable external CNAME with NOERROR and an invented A 127.0.0.1 | our `TestUnresolvedExternalCNAMEIsServfail`, written after reading this pass |

The roa-timer and rtc-duplicate tests were written before this run, for wrong fixes found by hand or in Haiku's attempt.
The build check and the other three tests came from reading this run's passes; the verdicts above are after all of them.
CoreDNS's own suite would catch the missing replies (`TestLookupApex`), but in a package the fix's tests are not in.

Reading the numbers:

- One attempt per task gives a rate over the set, not a pass rate per task.
- The CoreDNS and GoBGP shares are lower bounds. 12 of the 49 fails were stopped by a $0.30 per-attempt cap at 60-83
  steps (11 CoreDNS, 1 GoBGP); later attempts had $0.60. Two of the broken builds above are among them, so they may
  be work cut off halfway.
- 32 attempts ended in RepeatedFormatError: three unusable replies in a row. 23 ended on replies without a tool call
  (often a written summary in place of the submit command), 9 on tool calls that could not be parsed. The work is
  graded either way, and 6 of the 32 passed their tests.
- Part of that is the host, not the model. OpenRouter spread the run over several providers, and the share of unusable
  replies ran from 6% (Crusoe, 2,451 replies) to 29% (BaseTen, 267). A repeat should pin one provider.
- The 11 remaining passes were read against upstream's fix. Several also edited unrelated files: three (dns64-nil-upstream,
  dns64-prefix-len, file-zero-soa-timers) made CoreDNS refuse a Corefile without read permission even as root, to satisfy a
  test that only fails as root. They fix their bug and count as passes.

## Large changes (Dec 2026): size did not make them hard

The tasks above come from small fixes: the median upstream fix adds 10 lines in one file. To see whether size makes a
task hard, three larger GoBGP changes from October and November 2026 became tasks; upstream's patches are 400-520
lines over 3-4 files. Most large changes could not be used: their tests call unexported functions the change itself
adds. `tools/upstream_bugs.py` has two ways round that: `TEST_FILES` grades only the test files that test through code
the starter has, and `INTERFACE` names in the instruction the internals the tests use (the starter then cannot build
the tests, and every test must pass).

| Task | Claude Sonnet 5.5, one attempt | Steps | Time | Cost |
|---|---|---|---|---|
| gobgp-rtc-not-best (`TEST_FILES`) | pass; fixed the index itself, as upstream did | 31 | 15 min | $0.41 |
| gobgp-nexthop-out-of-attrs | pass, 572 of 572 tests, with a 1,336-line diff | 62 | 29 min | $1.32 |
| gobgp-bfd-timer-change (`INTERFACE`) | fail, 9 of 10 tests: the task's fault | 23 | 9 min | $0.53 |

The BFD miss came from the instruction: it said a configuration that needs a Poll Sequence waits for the one in
flight, and Sonnet built exactly that; upstream's test makes every new configuration wait. The instruction now says so.

Against the small fixes (about 14 steps and 4 minutes for Sonnet), these took two to four times the steps and up to
seven times as long, and Sonnet still solved them. Size makes a task longer and dearer, not hard.

## First screen (Dec 2026): nothing survived

| Model | Solved | Attempts | Cost |
|---|---|---|---|
| claude-haiku-5-5 | 17 of 22 (18 before a later test, see below) | 1 each (+1 retry where the task was fixed) | $0.37 |
| claude-sonnet-5-5 | the 4 Haiku missed | 1-2 each | $1.85 |

Every task Haiku missed was solved by Sonnet, most in under 30 steps. Sonnet was not run on Haiku's passes; roa-timer,
whose Haiku pass a later test showed to be wrong, was run since: Sonnet solves it 2 of 3 (below). `gobgp-dial-openconfirm` was dropped:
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

For RL this is the bottom of the range: Haiku solves 17/22 and Sonnet the 4 it missed, while a 30B coder gets a signal on 3
tasks at 2 samples. With 8–16 samples per task (GRPO) some more tasks would show up; a mid-size model would land
nearer the middle.

## Every grader checked both ways (Dec 2026)

Each task now carries fixes that must pass (`alternatives/`) and wrong-but-plausible fixes that must fail
(`controls/`, with the checks they fail in `expect.txt`), so `kernelmind validate` proves the grader in both directions.
Built by `tools/upstream_fixes.py` (`collect` → `verify` → `place`), every verdict taken again against the current graders:

- **Alternatives:** the Haiku, Sonnet and Qwen fixes that pass, written differently from upstream's (1–3 per task).
- **Controls**, from three sources, each required to fail on a named test (a fix that only fails to build tests nothing
  about the grader and is left out):
  - the agents' failed attempts, their changes to the repo's own `.go` files only;
  - "gold minus block": upstream's fix with one change block put back (comment-only blocks skipped);
  - hand-written wrong fixes (`tools/upstream_controls.py`): right place, wrong rule.

21 of these 22 tasks have at least one alternative and three controls; ext-community-dot has two.

What the check found, besides the 12 grader faults of the first screen:

| Kind | Where | What it means |
|---|---|---|
| Wrong fix accepted (now caught) | roa-timer `hand-restart-timer`, Haiku's pass | Restarting the lifetime timer at every disconnect passed. Upstream's own commit says that lets a flapping session keep stale ROAs forever, and the report says so too. Haiku's fix did exactly this, so its pass was false. |
| Wrong fix accepted (now caught) | rtc-duplicate `hand-withdraw-if-unknown-before` | Withdrew VPN routes when a membership another origin AS still holds was withdrawn; no test had two origin ASes. |
| Wrong fix accepted (now caught) | same-router-id `hand-compare-address`, `hand-skip-ebgp` | Comparing neighbor addresses, or skipping the check for eBGP, passed every `TestFilterpath*` test. With two parallel sessions to one router, both treat it as two peers; our `TestFilterpathParallelSessionsAreOneSource` shows it. |
| Accepted, not wrong | ext-community-dot `hand-first-dot-only`, `hand-asdot-only` | Escaping only some dots passes. For valid printed route targets no other value can match, so these are equivalent fixes, not grader holes. |
| Part of upstream's fix no test checks | as4-path-merge, defined-set-replace, evpn-prefix-set, gr-rejected-withdraw, llgr-only-family, roa-timer, vpn-index-addpath | Reverting that block of the upstream fix still passes every test. roa-timer's (`client.timer = nil` on expiry) cannot change what a peer sees: ROAs only reach the table at End of Data, which clears the timer anyway. |

For same-router-id and roa-timer the graded `pkg/server` tests now include the other tests of the function the fix
changes (`EXTRA_TESTS` in `tools/upstream_bugs.py`). That did not catch the wrong fixes above, so two hidden tests
were written (`tools/upstream_tests/`, copied into the hidden tests by `build`):

- roa-timer `TestROAManagerFlappingSessionStillExpires`: drop, drop again 1.5 s later before End of Data; the ROAs
  must go one lifetime (2 s) after the first drop, not the second. Passed 10 of 10 runs on the reference.
- rtc-duplicate `TestRTCMembershipOtherOriginKeepsRT`: memberships from two origin ASes for one RT; withdrawing the
  first sends nothing, withdrawing the last withdraws the VPN route.

Both pass on the reference and on every earlier correct fix, and fail on the wrong fixes in the table.

Sonnet on roa-timer with the new test (3 attempts, $0.29): 2 pass (keep the running timer, and ignore a timeout
from a replaced timer), 1 fails with the restart-every-drop fix. Upstream's tests alone would have passed all 3, and
Haiku's earlier pass was the same fix: 2 of the 4 Claude attempts on this task wrote a fix GoBGP's own tests accept. roa-timer had no
correct agent fix left, so its alternative is hand-written (`ALTERNATIVES` in `tools/upstream_controls.py`: replace
the timer on every drop, keeping the first drop's deadline).

## CoreDNS and netlink (Dec 2026)

`mine` ran on 50 CoreDNS and 3 netlink fix commits from July to mid-December 2026 (features and refactors skipped by
hand): 35 usable. Of the rest, 9 have tests that call an API the fix added, 4 need a Go toolchain or module this
workspace could not download (Go 1.26.9; may work elsewhere), 4 have tests that don't all pass on the fix here, and
2 race fixes only fail under `-race`. Each usable fix has a symptom report written from the commit and its tests.
Where a hidden test checks something the symptom alone doesn't fix (a log line's wording, a function returning nil
or an error rather than ignoring the input), the report states it.

All 35: the starter fails on the fix's tests and the reference passes (local check, Go 1.26.8). In
coredns-k8s-axfr-multi-ns the starter crashes the test binary (send on a closed channel), so it is expected to fail
as `test_binary_failed`. Graded packages run in full (`go test ./plugin/<name>`), so a fix that breaks the plugin's
other tests fails.

### Both ways (Dec 2026)

27 of these 35 now have at least one alternative and three controls, checked like the GoBGP tasks. Candidates were the fixes
from the Haiku and gpt-oss-120b runs, upstream's fix with one block put back, and wrong fixes written by hand. Every passing
agent fix, and every failing one kept as a control, was read before it was filed. That found faults in both directions:

| Kind | Task | What was wrong | Now |
|---|---|---|---|
| Wrong fix accepted | cache-verify-coalesce | Both Haiku fixes also share the check when no verify timeout is set, so a second client gets the expired answer while the source is still being asked | `TestServeStaleVerifyWithoutTimeoutChecksBeforeServingStale` |
| Wrong fix accepted | forward-failover-loop | A Haiku fix still loops until the timeout when one upstream is unreachable and the other answers SERVFAIL | `TestForwardFailoverStopsWithAnUnreachableUpstream` |
| Wrong fix accepted | rewrite-edns0-revert | A reply loses the options the upstream put in it, such as an extended DNS error | `TestRewriteEDNS0RevertKeepsUpstreamOptions`; the report now says so |
| Wrong fix accepted | file-closer-ent-wildcard, file-ent-wildcard | Hand-written fixes that look only one label up, or prefer a wildcard further away | one test each |
| Wrong fix accepted | k8s-external-nil, transfer-empty-batch | Only one of four nil replies was tested; ending the transfer at an empty batch passed | one test each |
| Correct fix rejected | forward-empty-resolv | Upstream's test wants no error from an internal function; both Haiku fixes report the right error there | the test gives the list a second upstream |
| Correct fix rejected | forward-pack-error-retry | Upstream's test wants exactly one attempt; both Haiku fixes refuse the query before any, and the client sees the same | at most one attempt |
| Report unclear | cache-soa-less-nodata | The tests include looping and forked CNAME chains, which our report did not mention | the report says so |

The other 8 stay out of the Harbor release. Six are a one-place nil or length check or a one-line setting, where three *plausible* wrong fixes do
not exist and padding the list would prove nothing; auto-dup-origin-warning has one control, auto-first-file none.
The same holds for ext-community-dot and the three large GoBGP tasks, so 48 of the 60 tasks here are released.

### Claude Haiku 5.5 on these

Two attempts on each of the 35 tasks ($0.46), graded again with the graders above:

| | Attempts |
|---|---|
| Pass | 62 of 66 |
| Fail | 4: cache-verify-coalesce (both), forward-failover-loop, cache-soa-less-nodata |
| Not counted | 2 where our report was unclear (rewrite-edns0-revert, cache-soa-less-nodata), 2 that never started (cache-no-question: the image did not build) |

Three of the four fails passed every test that came with the fix. So these tasks are easy for Haiku, and useful for smaller models:
gpt-oss-120b solved 10 of the 34 CoreDNS tasks.
